import os
import logging
import asyncio
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters, CallbackQueryHandler

# Load environment variables from .env file
load_dotenv()

from db import init_db, save_file_metadata, save_structured_data, save_document_embeddings, get_db_connection, get_all_files, delete_file, save_file_schema, check_file_exists, log_interaction
from processor import process_file
from rag import generate_embedding, handle_unstructured_query, handle_structured_query, route_query, get_file_summary, validate_and_enrich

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
    
    file_size = document.file_size

    # Download file
    new_file = await context.bot.get_file(file_id)
    file_path = f"downloads/{file_name}"
    os.makedirs("downloads", exist_ok=True)
    await new_file.download_to_drive(file_path)
    
    await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Processing {file_name}...")
    
    try:
        # Determine file type
        ext = file_name.split('.')[-1].lower()
        
        # Check if file already exists
        exists, existing_id, existing_size = check_file_exists(file_name, update.effective_user.id)
        if exists:
            # Check if size matches (approximate check, or strict)
            if existing_size != file_size:
                # Different size -> Update
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=f"🔄 File '{file_name}' exists but size has changed. Updating..."
                )
                success, msg = delete_file(existing_id, update.effective_user.id)
                if success:
                    clean_memory(update.effective_user.id, existing_id)
                else:
                    await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Error removing old version: {msg}")
                    return
            else:
                # Same size -> Skip
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=f"⚠️ File '{file_name}' already exists (File ID: {existing_id}). Skipping upload."
                )
                return

        # Save metadata
        db_file_id = save_file_metadata(file_name, ext, update.effective_user.id, file_size)
        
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
        # Retrieve ALL files (pass None as user_id)
        files = get_all_files(None)
        
        if not files:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="📁 No documents uploaded yet. Upload a file to get started!"
            )
            return
        
        import html
        
        # Send header
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="📚 <b>Your Uploaded Documents:</b>",
            parse_mode="HTML"
        )
        
        # Chunk files to avoid message length limits
        chunk_size = 5
        for i in range(0, len(files), chunk_size):
            chunk = files[i:i + chunk_size]
            message = ""
            for file_id, filename, file_type, uploaded_at in chunk:
                # Format timestamp
                timestamp = uploaded_at.strftime("%Y-%m-%d %H:%M")
                # Escape HTML special characters
                safe_filename = html.escape(filename)
                message += f"🔹 <b>ID {file_id}</b>: {safe_filename}\n"
                message += f"   Type: {file_type.upper()} | Uploaded: {timestamp}\n\n"
            
            try:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=message,
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.error(f"HTML parsing failed, falling back to plain text: {e}")
                plain_message = message.replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "")
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=plain_message
                )
            
            # Small delay to avoid hitting rate limits
            await asyncio.sleep(0.3)
        
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="💡 <i>Tip: Ask me questions about these documents!</i>",
            parse_mode="HTML"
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
        
        if success:
            clean_memory(user_id, file_id)
            log_interaction(user_id, f"/delete {file_id}", message, source_ids=[file_id], query_type='delete')
        else:
            log_interaction(user_id, f"/delete {file_id}", message, query_type='delete_empty')
            
        await context.bot.send_message(chat_id=update.effective_chat.id, text=message)
        
    except ValueError:
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Invalid file ID. It must be a number.")
    except Exception as e:
        logger.error(f"Error in delete_command: {e}")
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Error: {e}")

# Global dictionary to store user conversation history
# Format: {user_id: [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}
user_memory = {}

def clean_memory(user_id, deleted_file_id):
    """
    Removes conversation history entries related to a deleted file.
    Removes the bot response containing the source ID, and the preceding user message.
    """
    if user_id not in user_memory:
        return

    history = user_memory[user_id]
    new_history = []
    i = 0
    while i < len(history):
        msg = history[i]
        
        # Check if it's a bot message with the deleted source
        if msg.get("role") == "assistant" and "sources" in msg and deleted_file_id in msg["sources"]:
            # Found a message to delete. 
            # Also try to remove the preceding user message if it exists and hasn't been added yet
            if new_history and new_history[-1].get("role") == "user":
                new_history.pop()
            
            # Skip this bot message
            i += 1
            logger.info(f"Removed memory entry for deleted file {deleted_file_id}")
            continue
            
        new_history.append(msg)
        i += 1
    
    user_memory[user_id] = new_history

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        logger.info(f"Received message: {update.message.text} from {update.effective_user.id}")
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
                file_id = int(match.group(1))
                success, message = delete_file(file_id, user_id)
                
                if success:
                    clean_memory(user_id, file_id)
                    log_interaction(user_id, user_query, message, source_ids=[file_id], query_type='delete')
                else:
                    log_interaction(user_id, user_query, message, query_type='delete_empty')
                    
                await context.bot.send_message(chat_id=update.effective_chat.id, text=message)
                return

        # Check for greetings
        if lower_query.strip() in ["hello", "hi", "hey", "start"]:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="Hello! I am your RAG Agent. You can ask me questions about your uploaded documents or use /list to see what's available."
            )
            return

        # Check if user is asking about documents
        if any(keyword in lower_query for keyword in ["what document", "what file", "list document", "list file", "show document", "show file"]):
            await list_files_command(update, context)
            return
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        
        # Add user message to memory
        user_memory[user_id].append({"role": "user", "content": user_query})
        # Keep only last 10 messages to avoid context limit issues
        if len(user_memory[user_id]) > 10:
            user_memory[user_id] = user_memory[user_id][-10:]
        
        # Use intelligent routing
        logger.info("Routing query...")
        file_id, query_type, intent = route_query(user_query, user_id, history=user_memory[user_id])
        logger.info(f"Routed to: File={file_id}, Type={query_type}, Intent={intent}")
        
        response = ""
        source_ids = []
        reply_markup = None
        
        if intent == 'describe' and file_id:
            logger.info(f"Routing to summary handler for file {file_id}")
            response, source_ids = get_file_summary(file_id)
        elif file_id and query_type == 'structured':
            # Handle structured query (SQL)
            logger.info(f"Routing to structured handler for file {file_id}")
            # Import newly refactored function
            from rag import handle_structured_query
            from telegram import InlineKeyboardButton, InlineKeyboardMarkup
            
            # Unpack new return values
            rag_response, rag_sources, sql_query, truncated = handle_structured_query(user_query, file_id, history=user_memory[user_id][:-1])
            
            response = rag_response
            source_ids = rag_sources
            
            # Show "Download CSV" button if truncated
            if truncated and sql_query:
                # Store SQL for retrieval in callback
                context.user_data['last_sql_query'] = sql_query
                keyboard = [
                    [InlineKeyboardButton("Download Full CSV", callback_data='download_csv')]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Validate and Enrich (Structured)
            logger.info("Validating structured response...")
            response = validate_and_enrich(user_query, response, context=None)

            # Send message immediately for structured queries to include the button
            try:
                await update.message.reply_text(response, parse_mode="Markdown", reply_markup=reply_markup)
                log_interaction(user_id, user_query, response, source_ids=source_ids, query_type='structured')
            except Exception as e:
                logger.error(f"Error sending message with Markdown for structured query: {e}. Falling back to plain text.")
                await update.message.reply_text(response, reply_markup=reply_markup)
                log_interaction(user_id, user_query, response, source_ids=source_ids, query_type='structured')
                
        else:
            # Default to unstructured RAG (vector search)
            logger.info("Routing to unstructured handler")
            
            # 1. Run standard RAG
            rag_response, rag_sources = handle_unstructured_query(user_query, history=user_memory[user_id][:-1])
            
            # 2. Run Global Search on Structured Data
            # We only do this if it's not a clear "direct answer" from RAG or if we want to be thorough
            # The user asked for "searching tools in unstructured data... for structure data maybe use..."
            # So we should combine them.
            from rag import search_structured_files
            struct_matches = search_structured_files(user_query, user_id)
            
            response = rag_response
            source_ids = rag_sources
            
            if struct_matches:
                match_text = "\n\nI also found relevant information in these structured files:\n"
                for mid, mname in struct_matches:
                    match_text += f"- *{mname}* (ID: {mid})\n"
                    source_ids.append(mid)
                
                # Avoid duplicating logic if RAG said "I don't know"
                if "couldn't find" in response or "don't know" in response:
                    response = "I couldn't find a direct answer in the text documents, but I found potential matches in these files:" + match_text.replace("I also found...", "")
                    response += "\nYou can query them directly using `/sql <id> <question>` or ask me specific questions about them."
                else:
                    response += match_text
                    
            # Deduplicate source_ids
            source_ids = list(set(source_ids))
        
        # Add bot response to memory with sources
        # Only add if response was not sent immediately (i.e., not a structured query with button)
        if not (file_id and query_type == 'structured') and intent != 'describe':
            
            # Validate and Enrich (Unstructured/Standard)
            logger.info("Validating unstructured response...")
            response = validate_and_enrich(user_query, response, context=user_memory[user_id][:-1])

            user_memory[user_id].append({"role": "assistant", "content": response, "sources": source_ids})
            
            try:
                await context.bot.send_message(chat_id=update.effective_chat.id, text=response, parse_mode="Markdown")
                log_interaction(user_id, user_query, response, source_ids=source_ids, query_type='unstructured')
            except Exception as e:
                logger.error(f"Error sending message with Markdown: {e}. Falling back to plain text.")
                await context.bot.send_message(chat_id=update.effective_chat.id, text=response)
                log_interaction(user_id, user_query, response, source_ids=source_ids, query_type='unstructured')
        
        elif intent == 'describe':
             # Send summary directly without validation (it comes from DB metadata)
             user_memory[user_id].append({"role": "assistant", "content": response, "sources": source_ids})
             await context.bot.send_message(chat_id=update.effective_chat.id, text=response, parse_mode="Markdown")
             log_interaction(user_id, user_query, response, source_ids=source_ids, query_type='describe')

    except Exception as e:
        logger.error(f"Critical error in handle_message: {e}", exc_info=True)
        print(f"CRITICAL ERROR: {e}") # Force print to console
        try:
            await context.bot.send_message(chat_id=update.effective_chat.id, text=f"An internal error occurred: {str(e)}")
        except:
            pass

async def sql_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        args = context.args
        if len(args) < 2:
            await context.bot.send_message(chat_id=update.effective_chat.id, text="Usage: /sql <file_id> <query>")
            return
        
        file_id = int(args[0])
        query = " ".join(args[1:])
        
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        response, source_ids = handle_structured_query(query, file_id)
        
        await context.bot.send_message(chat_id=update.effective_chat.id, text=response)
    except ValueError:
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Invalid file_id. It must be a number.")
    except Exception as e:
        logger.error(f"Error in sql_command: {e}")
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Error: {e}")

async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Parses the CallbackQuery and handles button clicks."""
    query = update.callback_query
    await query.answer() # Acknowledge
    
    if query.data == 'download_csv':
        sql_query = context.user_data.get('last_sql_query')
        if not sql_query:
            await query.edit_message_text(text="Sorry, the data for this query is no longer available.")
            return

        await query.message.reply_text("Generating CSV... please wait.")
        
        try:
            from rag import execute_sql_to_csv
            csv_data = execute_sql_to_csv(sql_query)
            
            if csv_data:
                await context.bot.send_document(
                    chat_id=query.message.chat_id,
                    document=csv_data,
                    filename="results.csv",
                    caption="Here is the full result set."
                )
            else:
                await query.message.reply_text("Failed to generate CSV (no data returned).")
        except Exception as e:
            logger.error(f"Error sending CSV: {e}")
            await query.message.reply_text("An error occurred while generating the file.")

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
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    application.add_handler(CallbackQueryHandler(button_click))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    application.add_handler(start_handler)
    application.add_handler(help_handler)
    application.add_handler(list_handler)
    application.add_handler(delete_handler)
    application.add_handler(sql_handler)
    
    logger.info("Bot is running...")
    application.run_polling()
