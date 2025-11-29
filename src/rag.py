import os
import openai
import logging
from db import get_db_connection, search_vectors, get_all_files, get_file_schema

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize OpenAI client
client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def route_query(user_query, user_id):
    """
    Determines if the query is about a specific file and which one.
    Returns: (file_id, file_type, intent) or (None, None, None)
    intent can be 'query' or 'describe'
    """
    try:
        files = get_all_files(user_id)
        if not files:
            return None, None, None
            
        files_info = "\n".join([f"ID: {f[0]}, Name: {f[1]}, Type: {f[2]}" for f in files])
        
        system_prompt = f"""You are a query router. Your job is to determine if a user's question is about a specific file from the list below.
        
Available Files:
{files_info}

Rules:
1. If the user mentions a specific file name OR a keyword that partially matches a file name (e.g. "Zara" for "Zara_Sales_Analysis.csv"), return the File ID and 'structured' (for CSV/XLS) or 'unstructured' (for PDF/DOC).
2. If the user asks about a PDF, DOCX, or TXT file, return the File ID and 'unstructured'.
3. If the user explicitly asks to "describe", "what is", "tell me about", "summarize", or "explain" a specific document/ID, return the intent as 'describe'. Otherwise, default to 'query'.
4. If it's ambiguous or a general question, return 'None'.

Return ONLY the result in this format: ID, TYPE, INTENT
Example: 2, structured, query
Example: 3, unstructured, describe
Example: None
"""
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_query}
            ],
            temperature=0
        )
        
        result = response.choices[0].message.content.strip()
        logger.info(f"Router decision: {result}")
        
        if "None" in result or "," not in result:
            return None, None, None
            
        parts = result.split(',')
        if len(parts) == 3:
            file_id_str, query_type, intent = parts
            return int(file_id_str.strip()), query_type.strip().lower(), intent.strip().lower()
        elif len(parts) == 2:
            # Backwards compatibility if LLM forgets intent
            file_id_str, query_type = parts
            return int(file_id_str.strip()), query_type.strip().lower(), 'query'
        else:
            return None, None, None
        
    except Exception as e:
        logger.error(f"Error in routing: {e}")
        return None, None, None

def get_file_summary(file_id):
    """Retrieves metadata and a content preview for a file."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # 1. Get Metadata
        cur.execute("SELECT filename, file_type, upload_date FROM file_metadata WHERE id = %s", (file_id,))
        meta = cur.fetchone()
        if not meta:
            return "File not found."
            
        filename, file_type, upload_date = meta
        # Escape underscores for Markdown
        safe_filename = filename.replace("_", "\\_")
        summary = f"📄 *Document Summary*\n\n"
        summary += f"*Filename:* {safe_filename}\n"
        summary += f"*Type:* {file_type.upper()}\n"
        summary += f"*Uploaded:* {upload_date.strftime('%Y-%m-%d %H:%M')}\n\n"
        
        # 2. Get Content Preview
        summary += "*Content Preview:*\n"
        
        if file_type in ['csv', 'xls', 'xlsx']:
            # Structured: Get first 3 rows
            cur.execute("SELECT data FROM structured_records WHERE file_id = %s ORDER BY row_index LIMIT 3", (file_id,))
            rows = cur.fetchall()
            if rows:
                for i, row in enumerate(rows):
                    summary += f"Row {i+1}: {row[0]}\n"
            else:
                summary += "No data records found.\n"
        else:
            # Unstructured: Get 2 random chunks
            cur.execute("SELECT content_chunk FROM document_embeddings WHERE file_id = %s LIMIT 2", (file_id,))
            chunks = cur.fetchall()
            if chunks:
                for i, chunk in enumerate(chunks):
                    # Truncate chunk if too long
                    text = chunk[0][:200] + "..." if len(chunk[0]) > 200 else chunk[0]
                    summary += f"Chunk {i+1}: \"{text}\"\n\n"
            else:
                summary += "No text content found.\n"
                
        return summary
        
    except Exception as e:
        logger.error(f"Error getting file summary: {e}")
        return f"Error retrieving summary: {e}"
    finally:
        conn.close()

def generate_embedding(text):
    """Generates an embedding for the given text using OpenAI."""
    try:
        response = client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error(f"Error generating embedding: {e}")
        raise

def query_llm(system_prompt, user_query):
    """Queries the LLM with a system prompt and user query."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o", # Or gpt-3.5-turbo
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_query}
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"Error querying LLM: {e}")
        return "Sorry, I encountered an error processing your request."

def handle_unstructured_query(user_query, history=None):
    """
    Handles queries for unstructured data (RAG).
    1. Generate embedding for query.
    2. Search vector DB for relevant chunks.
    3. Construct prompt with context.
    4. Query LLM.
    """
    try:
        query_embedding = generate_embedding(user_query)
        results = search_vectors(query_embedding)
        
        if not results:
            return "I couldn't find any relevant information in the uploaded documents."
        
        context = "\n\n".join([row[0] for row in results])
        
        history_text = ""
        if history:
            history_text = "Conversation History:\n" + "\n".join([f"{msg['role']}: {msg['content']}" for msg in history]) + "\n\n"
        
        system_prompt = f"""You are a helpful assistant. Use the following context to answer the user's question.
If the answer is not in the context, say you don't know.

{history_text}Context:
{context}
"""
        return query_llm(system_prompt, user_query)
    except Exception as e:
        logger.error(f"Error in handle_unstructured_query: {e}")
        return "An error occurred while searching documents."

def handle_structured_query(user_query, file_id, history=None):
    """
    Handles queries for structured data (Text-to-SQL).
    1. Fetch schema/sample data for the file.
    2. Ask LLM to generate SQL.
    3. Execute SQL.
    4. Summarize result.
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Get schema from database
        schema_rows = get_file_schema(file_id)
        
        if not schema_rows:
            # Fallback to old method if no schema found (e.g. old files)
            cur.execute("SELECT data FROM structured_records WHERE file_id = %s LIMIT 1;", (file_id,))
            result = cur.fetchone()
            if not result:
                return "No data found for this file."
            sample_data = result[0]
            keys = list(sample_data.keys())
            schema_desc = f"JSON objects with keys: {keys}"
        else:
            # Format schema for prompt
            # schema_rows is list of (column_name, data_type)
            schema_desc = "Columns:\n" + "\n".join([f"- {col} ({dtype})" for col, dtype in schema_rows])
        
        history_text = ""
        if history:
            history_text = "Conversation History:\n" + "\n".join([f"{msg['role']}: {msg['content']}" for msg in history]) + "\n\n"
        
        # Construct prompt for SQL generation
        # We are querying the 'structured_records' table which has a 'data' JSONB column.
        # The user wants to query the content inside 'data'.
        # Example SQL: SELECT data->>'column' FROM structured_records WHERE file_id = ...
        
        system_prompt = f"""You are a SQL expert. Convert the user's question into a PostgreSQL query.
The table name is `structured_records`.
It has columns: `id`, `file_id`, `row_index`, `data` (JSONB).
The `data` column contains the structured data.
The `file_id` is {file_id}.

Schema of the data inside the JSONB column:
{schema_desc}

{history_text}Return ONLY the SQL query. Do not include markdown formatting or explanations.
Rules:
1. The query should extract values from the `data` column using JSON operators (->>).
2. **ALWAYS CAST** numerical values to `numeric` or `int` before performing arithmetic or aggregation (e.g. `SUM((data->>'Price')::numeric)`).
3. JSON keys are **Case Sensitive**. Use the exact column names from the schema.
4. Filter by `file_id = {file_id}`.

Example: SELECT SUM((data->>'Price')::numeric) FROM structured_records WHERE file_id = {file_id};
"""
        sql_query = query_llm(system_prompt, user_query)
        sql_query = sql_query.strip().replace("```sql", "").replace("```", "")
        
        logger.info(f"Generated SQL: {sql_query}")
        
        # Execute SQL (Safety check needed in production!)
        cur.execute(sql_query)
        rows = cur.fetchall()
        
        if not rows:
            return "No results found."
        
        # Summarize results if too many, or just return them
        if len(rows) > 10:
            return f"Found {len(rows)} results. First 5: {rows[:5]}"
        
        return f"Results: {rows}"
        
    except Exception as e:
        logger.error(f"Error in handle_structured_query: {e}")
        return f"Could not process structured query. Error: {e}"
    finally:
        conn.close()
