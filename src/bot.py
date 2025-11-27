import os
import logging
import asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters

from db import init_db, save_file_metadata, save_structured_data, save_document_embeddings, get_db_connection
from processor import process_file
from rag import generate_embedding, handle_unstructured_query, handle_structured_query

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="Hi! I'm your RAG Agent. Upload a file (PDF, DOCX, TXT, CSV, Excel) to get started. You can then ask me questions about it."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="""
Commands:
/start - Start the bot
/help - Show this help message
/sql <file_id> <query> - Query a structured file (CSV/Excel) using natural language.
        """
    )

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    document = update.message.document
    file_id = document.file_id
    file_name = document.file_name
    
    # Download file
    new_file = await context.bot.get_file(file_id)
    file_path = f"downloads/{file_name}"
    os.makedirs("downloads", exist_ok=True)
    await new_file.download_to_drive(file_path)
    
    await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Processing {file_name}...")
    
    try:
        # Determine file type
        ext = file_name.split('.')[-1].lower()
        
        # Save metadata
        db_file_id = save_file_metadata(file_name, ext, update.effective_user.id)
        
        # Process file
        processed_data = process_file(file_path, ext)
        
        if ext in ['csv', 'xls', 'xlsx']:
            # Structured data
            save_structured_data(db_file_id, processed_data)
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"Processed structured file. File ID: {db_file_id}. You can query it using /sql {db_file_id} <question>"
            )
        else:
            # Unstructured data
            # Generate embeddings
            embeddings = []
            for chunk in processed_data:
                emb = generate_embedding(chunk)
                embeddings.append(emb)
            
            save_document_embeddings(db_file_id, processed_data, embeddings)
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"Processed document. File ID: {db_file_id}. You can now ask questions about it."
            )
            
    except Exception as e:
        logger.error(f"Error processing file: {e}")
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Error processing file: {e}")
    finally:
        # Cleanup
        if os.path.exists(file_path):
            os.remove(file_path)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_query = update.message.text
    
    # Default to unstructured RAG
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    response = handle_unstructured_query(user_query)
    
    await context.bot.send_message(chat_id=update.effective_chat.id, text=response)

async def sql_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        args = context.args
        if len(args) < 2:
            await context.bot.send_message(chat_id=update.effective_chat.id, text="Usage: /sql <file_id> <query>")
            return
        
        file_id = int(args[0])
        query = " ".join(args[1:])
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        response = handle_structured_query(query, file_id)
        
        await context.bot.send_message(chat_id=update.effective_chat.id, text=response)
    except ValueError:
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Invalid file_id. It must be a number.")
    except Exception as e:
        logger.error(f"Error in sql_command: {e}")
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Error: {e}")

if __name__ == '__main__':
    # Initialize DB
    init_db()
    
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN not found in environment variables.")
        exit(1)
        
    application = ApplicationBuilder().token(token).build()
    
    start_handler = CommandHandler('start', start)
    help_handler = CommandHandler('help', help_command)
    sql_handler = CommandHandler('sql', sql_command)
    doc_handler = MessageHandler(filters.Document.ALL, handle_document)
    msg_handler = MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message)
    
    application.add_handler(start_handler)
    application.add_handler(help_handler)
    application.add_handler(sql_handler)
    application.add_handler(doc_handler)
    application.add_handler(msg_handler)
    
    logger.info("Bot is running...")
    application.run_polling()
