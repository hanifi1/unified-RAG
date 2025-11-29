import os
import logging
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters

# Load environment variables from .env file
load_dotenv()

from db import init_db, save_file_metadata, save_structured_data, save_document_embeddings, get_db_connection, get_all_files, delete_file, save_file_schema
from processor import process_file
from rag import generate_embedding, handle_unstructured_query, handle_structured_query, route_query, get_file_summary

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
/list - Show all uploaded documents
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
            
            # Infer and save schema
            if processed_data:
                # Use the first row to infer schema
                first_row = processed_data[0]
                schema_info = []
                for key, value in first_row.items():
                    # Simple type inference
                    dtype = 'TEXT'
                    if isinstance(value, int):
                        dtype = 'INTEGER'
                    elif isinstance(value, float):
                        dtype = 'FLOAT'
                    elif isinstance(value, bool):
                        dtype = 'BOOLEAN'
                    schema_info.append((key, dtype))
                
                save_file_schema(db_file_id, schema_info)
                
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

async def list_files_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lists all uploaded documents."""
    try:
        user_id = update.effective_user.id
        files = get_all_files(user_id)
        
        if not files:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="📁 No documents uploaded yet. Upload a file to get started!"
            )
            return
        
        import html
        # Format the file list
        message = "📚 <b>Your Uploaded Documents:</b>\n\n"
        for file_id, filename, file_type, uploaded_at in files:
            # Format timestamp
            timestamp = uploaded_at.strftime("%Y-%m-%d %H:%M")
            # Escape HTML special characters
            safe_filename = html.escape(filename)
            message += f"🔹 <b>ID {file_id}</b>: {safe_filename}\n"
            message += f"   Type: {file_type.upper()} | Uploaded: {timestamp}\n\n"
        
        message += "\n💡 <i>Tip: Ask me questions about these documents!</i>"
        
        try:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=message,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"HTML parsing failed, falling back to plain text: {e}")
            # Fallback to plain text
            plain_message = message.replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "")
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=plain_message
            )
            
    except Exception as e:
        logger.error(f"Error in list_files_command: {e}")
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"Error retrieving files: {e}"
        )

async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deletes a file by ID."""
    try:
        args = context.args
        if not args:
            await context.bot.send_message(chat_id=update.effective_chat.id, text="Usage: /delete <file_id>")
            return
            
        file_id = int(args[0])
        user_id = update.effective_user.id
        
        success, message = delete_file(file_id, user_id)
        await context.bot.send_message(chat_id=update.effective_chat.id, text=message)
        
    except ValueError:
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Invalid file ID. It must be a number.")
    except Exception as e:
        logger.error(f"Error in delete_command: {e}")
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Error: {e}")

# Global dictionary to store user conversation history
# Format: {user_id: [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}
user_memory = {}

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_query = update.message.text
    user_id = update.effective_user.id
    
    # Initialize memory for new users
    if user_id not in user_memory:
        user_memory[user_id] = []
    
    # Check for natural language delete requests
    lower_query = user_query.lower()
    if "delete" in lower_query or "remove" in lower_query:
        # Extraction logic: look for "file", "document", "doc", "id" followed by a number
        import re
        # Matches: "delete file 1", "delete id 1", "remove doc 1", "delete 1", "delete document id 1"
        match = re.search(r'(?:delete|remove)\s+(?:(?:file|document|doc|id|number|no\.?|#)\s*)*(\d+)', lower_query)
        if match:
            file_id = int(match.group(1))
            success, message = delete_file(file_id, user_id)
            await context.bot.send_message(chat_id=update.effective_chat.id, text=message)
            return

    # Check if user is asking about documents
    if any(keyword in lower_query for keyword in ["what documents", "what files", "list documents", "list files", "show documents", "show files"]):
        await list_files_command(update, context)
        return
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    
    # Add user message to memory
    user_memory[user_id].append({"role": "user", "content": user_query})
    # Keep only last 10 messages to avoid context limit issues
    if len(user_memory[user_id]) > 10:
        user_memory[user_id] = user_memory[user_id][-10:]
    
    # Use intelligent routing
    file_id, query_type, intent = route_query(user_query, user_id)
    
    if intent == 'describe' and file_id:
        logger.info(f"Routing to summary handler for file {file_id}")
        response = get_file_summary(file_id)
    elif file_id and query_type == 'structured':
        logger.info(f"Routing to structured handler for file {file_id}")
        # Pass history to structured handler
        response = handle_structured_query(user_query, file_id, history=user_memory[user_id][:-1])
    else:
        # Default to unstructured RAG (vector search)
        logger.info("Routing to unstructured handler")
        # Pass history to unstructured handler
        response = handle_unstructured_query(user_query, history=user_memory[user_id][:-1])
    
    # Add bot response to memory
    user_memory[user_id].append({"role": "assistant", "content": response})
    
    try:
        await context.bot.send_message(chat_id=update.effective_chat.id, text=response, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error sending message with Markdown: {e}. Falling back to plain text.")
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
    list_handler = CommandHandler('list', list_files_command)
    delete_handler = CommandHandler('delete', delete_command)
    sql_handler = CommandHandler('sql', sql_command)
    doc_handler = MessageHandler(filters.Document.ALL, handle_document)
    msg_handler = MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message)
    
    application.add_handler(start_handler)
    application.add_handler(help_handler)
    application.add_handler(list_handler)
    application.add_handler(delete_handler)
    application.add_handler(sql_handler)
    application.add_handler(doc_handler)
    application.add_handler(msg_handler)
    
    logger.info("Bot is running...")
    application.run_polling()
