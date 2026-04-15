import os
import logging
import shutil
import uuid
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from db import (
    init_db, 
    save_file_metadata, 
    save_structured_data, 
    save_document_embeddings, 
    get_all_files, 
    delete_file, 
    save_file_schema, 
    check_file_exists, 
    log_interaction
)
from processor import process_file
from rag import (
    generate_embedding, 
    handle_unstructured_query, 
    handle_structured_query, 
    route_query, 
    get_file_summary, 
    validate_and_enrich,
    search_structured_files
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Unified RAG Agent Web")

# Global memory for the web interface (simulating session)
# For a production app, use a database or Redis for session management
user_memory = {}

# Ensure downloads directory exists
os.makedirs("downloads", exist_ok=True)

# API Models
class ChatRequest(BaseModel):
    message: str
    user_id: str = "web_user"

class ChatResponse(BaseModel):
    response: str
    sources: List[int] = []
    query_type: str = "unstructured"

@app.on_event("startup")
def startup_event():
    init_db()

# Serve static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def read_root():
    return JSONResponse(status_code=200, content={"message": "RAG API is running. Visit /static/index.html for the UI."})

@app.post("/upload")
async def upload_file(background_tasks: BackgroundTasks, file: UploadFile = File(...), user_id: str = Form("web_user")):
    file_name = file.filename
    file_path = f"downloads/{file_name}"
    
    # Save file temporarily
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    file_size = os.path.getsize(file_path)
    ext = file_name.split('.')[-1].lower()
    
    # Check if file exists
    # For web_user, we use a numeric ID in the DB, let's map "web_user" to 1
    db_user_id = 1 
    
    # Global check (None) to handle replacements across all users
    exists, existing_id, _ = check_file_exists(file_name, None)
    if exists:
        logger.info(f"Replacing existing file {file_name} (ID: {existing_id})")
        delete_file(existing_id, None)

    # Save metadata
    db_file_id = save_file_metadata(file_name, ext, db_user_id, file_size)
    
    # Process file (doing this synchronously for simplicity in this example, but background_tasks is better)
    try:
        processed_data = process_file(file_path, ext)
        
        if ext in ['csv', 'xls', 'xlsx']:
            save_structured_data(db_file_id, processed_data)
            if processed_data:
                first_row = processed_data[0]
                schema_info = []
                for key, value in first_row.items():
                    dtype = 'TEXT'
                    if isinstance(value, int): dtype = 'INTEGER'
                    elif isinstance(value, float): dtype = 'FLOAT'
                    elif isinstance(value, bool): dtype = 'BOOLEAN'
                    schema_info.append((key, dtype))
                save_file_schema(db_file_id, schema_info)
        else:
            embeddings = []
            for chunk in processed_data:
                emb = generate_embedding(chunk)
                embeddings.append(emb)
            save_document_embeddings(db_file_id, processed_data, embeddings)
            
        return {"message": f"File '{file_name}' uploaded and processed successfully.", "file_id": db_file_id}
    except Exception as e:
        logger.error(f"Error processing file: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

@app.get("/files")
async def list_files():
    files = get_all_files(None)
    result = []
    for f in files:
        result.append({
            "id": f[0],
            "filename": f[1],
            "type": f[2],
            "uploaded_at": f[3].isoformat()
        })
    return result

@app.delete("/files/{file_id}")
async def remove_file(file_id: int):
    # Mapping web_user to 1
    db_user_id = 1
    success, message = delete_file(file_id, db_user_id)
    if not success:
        raise HTTPException(status_code=404, detail=message)
    return {"message": message}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    user_id = request.user_id
    user_query = request.message
    db_user_id = 1 # Mapping web_user to 1
    
    if user_id not in user_memory:
        user_memory[user_id] = []
    
    # Add to memory
    user_memory[user_id].append({"role": "user", "content": user_query})
    if len(user_memory[user_id]) > 10:
        user_memory[user_id] = user_memory[user_id][-10:]
    
    # NEW: Handle natural language delete requests
    lower_query = user_query.lower()
    if any(k in lower_query for k in ["delete", "remove"]):
        import re
        # Find all numbers in the query
        ids = [int(n) for n in re.findall(r'\d+', lower_query)]
        if ids:
            results = []
            for fid in ids:
                # Use None for global admin deletion from the web
                success, msg = delete_file(fid, None)
                results.append(f"ID {fid}: {msg}")
            
            response_text = "🗑️ **Deletion Results:**\n" + "\n".join(results)
            # Log the deletion
            log_interaction(db_user_id, user_query, response_text, source_ids=ids, query_type='delete')
            return ChatResponse(response=response_text, sources=ids, query_type='delete')

    try:
        file_id, query_type, intent = route_query(user_query, db_user_id, history=user_memory[user_id])
        
        response_text = ""
        source_ids = []
        
        if intent == 'describe' and file_id:
            response_text, source_ids = get_file_summary(file_id)
        elif file_id and query_type == 'structured':
            rag_response, rag_sources, sql_query, truncated = handle_structured_query(
                user_query, file_id, history=user_memory[user_id][:-1]
            )
            response_text = validate_and_enrich(user_query, rag_response, context=None)
            source_ids = rag_sources
        else:
            rag_response, rag_sources = handle_unstructured_query(user_query, history=user_memory[user_id][:-1])
            struct_matches = search_structured_files(user_query, None)
            
            response_text = rag_response
            source_ids = rag_sources
            
            if struct_matches:
                match_text = "\n\nI also found relevant information in these structured files:\n"
                for mid, mname in struct_matches:
                    match_text += f"- {mname} (ID: {mid})\n"
                    source_ids.append(mid)
                
                if "couldn't find" in response_text.lower() or "don't know" in response_text.lower():
                    response_text = "I couldn't find a direct answer in the text documents, but I found potential matches in these files:" + match_text.replace("I also found...", "")
                else:
                    response_text += match_text
            
            source_ids = list(set(source_ids))
            response_text = validate_and_enrich(user_query, response_text, context=user_memory[user_id][:-1])

        # Add to memory
        user_memory[user_id].append({"role": "assistant", "content": response_text, "sources": source_ids})
        
        # Log interaction
        log_interaction(db_user_id, user_query, response_text, source_ids=source_ids, query_type=query_type or intent or "unstructured")
        
        return ChatResponse(response=response_text, sources=source_ids, query_type=query_type or intent or "unstructured")
        
    except Exception as e:
        logger.error(f"Error in chat: {e}")
        return ChatResponse(response=f"Sorry, an error occurred: {str(e)}", sources=[], query_type="error")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
