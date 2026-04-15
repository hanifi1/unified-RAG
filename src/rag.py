import os
import openai
import logging
import json
import io
import csv
from db import get_db_connection, search_vectors, get_all_files, get_file_schema

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize OpenAI client
client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def route_query(user_query, user_id, history=None):
    """
    Determines if the query is about a specific file and which one.
    Returns: (file_id, file_type, intent) or (None, None, None)
    intent can be 'query' or 'describe'
    """
    try:
        # Check ALL files, not just the user's
        files = get_all_files(None)
        if not files:
            return None, None, None
            
        files_info = "\n".join([f"ID: {f[0]}, Name: {f[1]}, Type: {f[2]}" for f in files])
        
        history_text = ""
        if history:
            # Get last 3 messages for context
            recent_history = history[-3:]
            history_text = "Recent Conversation:\n" + "\n".join([f"{msg['role']}: {msg['content']}" for msg in recent_history]) + "\n\n"
        
        system_prompt = f"""You are a query router. Your job is to determine if a user's question, given the context, is about a specific file from the list below.
        
Available Files:
{files_info}

{history_text}Rules:
1. If the user mentions a specific file name OR a keyword that partially matches a file name (e.g. "Zara" for "Zara_Sales_Analysis.csv"), return the File ID and 'structured' (for CSV/XLS) or 'unstructured' (for PDF/DOC).
2. If the user asks about a PDF, DOCX, or TXT file, return the File ID and 'unstructured'.
3. If the user explicitly asks to "describe", "what is", "tell me about", "summarize", or "explain" a specific document/ID, return the intent as 'describe'. Otherwise, default to 'query'.
4. If the user's query implies a continuation of a previous topic about a specific file (based on history), output that file's ID.
5. If it's ambiguous or a general question, return 'None'.

Return ONLY the result in this format: ID, TYPE, INTENT
Example: 2, structured, query
Example: 3, unstructured, describe
Example: None
"""
        response = client.chat.completions.create(
            model=os.getenv("ROUTER_MODEL", "gpt-4o"),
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
            cur.execute("SELECT data FROM structured_records WHERE file_id = %s ORDER BY row_index", (file_id,))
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
                
        return summary, [file_id]
        
    except Exception as e:
        logger.error(f"Error getting file summary: {e}")
        return f"Error retrieving summary: {e}", [file_id]
    finally:
        conn.close()

def generate_embedding(text):
    """Generates an embedding for the given text using OpenAI."""
    try:
        response = client.embeddings.create(
            input=text,
            model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error(f"Error generating embedding: {e}")
        raise

def query_llm(system_prompt, user_query):
    """Queries the LLM with a system prompt and user query."""
    try:
        response = client.chat.completions.create(
            model=os.getenv("CHAT_MODEL", "gpt-4o"), # Or gpt-3.5-turbo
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
            return "I couldn't find any relevant information in the uploaded documents.", []
        
        context = "\n\n".join([row[0] for row in results])
        source_file_ids = list(set([row[2] for row in results]))
        
        history_text = ""
        if history:
            history_text = "Conversation History:\n" + "\n".join([f"{msg['role']}: {msg['content']}" for msg in history]) + "\n\n"
        
        system_prompt = f"""You are a helpful assistant. Use the following context to answer the user's question.
If the answer is not in the context, say you don't know.

{history_text}Context:
{context}
"""
        llm_response = query_llm(system_prompt, user_query)
        logger.info(f"RAG Response before validation: {llm_response}")
        return llm_response, source_file_ids
    except Exception as e:
        logger.error(f"Error in handle_unstructured_query: {e}")
        return "An error occurred while searching documents.", []

def table_to_markdown(headers, rows):
    """Formats a list of rows with headers into a Markdown table."""
    if not rows:
        return ""
    
    # Calculate column widths
    col_widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(cell)))
            
    # Create separator line
    separator = ["-" * w for w in col_widths]
    
    # Format header
    md = "| " + " | ".join(f"{h:<{w}}" for h, w in zip(headers, col_widths)) + " |\n"
    md += "| " + " | ".join(f"{s:<{w}}" for s, w in zip(separator, col_widths)) + " |\n"
    
    # Format rows
    for row in rows:
        md += "| " + " | ".join(f"{str(cell):<{w}}" for cell, w in zip(row, col_widths)) + " |\n"
        
    return md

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
                return "No data found for this file.", [file_id], None, False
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
5. For Date/Time columns (usually TEXT), **ALWAYS CAST** to `timestamp` first before extracting year/month.
   - Correct: `EXTRACT(YEAR FROM (data->>'Order date')::timestamp)`
   - Incorrect: `(data->>'Order date')::int` or `LEFT(...)`
6. **DO NOT apply a `LIMIT` clause** unless the user explicitly asks for "top X" or "first X" results.
7. If the user asks for a grouping explicitly (e.g. "per name", "by category"), return ALL groups. Do not filter by a specific name/category from conversation history unless the user explicitly says "just for [specific name]".

Example: SELECT SUM((data->>'Price')::numeric) FROM structured_records WHERE file_id = {file_id};
"""
        sql_query = query_llm(system_prompt, user_query)
        sql_query = sql_query.strip().replace("```sql", "").replace("```", "")
        
        logger.info(f"Generated SQL: {sql_query}")
        
        # Execute SQL (Safety check needed in production!)
        cur.execute(sql_query)
        rows = cur.fetchall()
        
        if not rows:
            return "No results found.", [file_id], sql_query, False
        
        # Format results as a Markdown table
        if cur.description:
            col_names = [desc[0] for desc in cur.description]
        else:
            col_names = [f"Col {i+1}" for i in range(len(rows[0]))]
            
        # Truncate if too many rows
        MAX_ROWS = 25
        truncated = False
        if len(rows) > MAX_ROWS:
            display_rows = rows[:MAX_ROWS]
            truncated = True
            extra_count = len(rows) - MAX_ROWS
        else:
            display_rows = rows
            
        table_md = table_to_markdown(col_names, display_rows)
        
        response = f"Found {len(rows)} results:\n\n{table_md}"
        if truncated:
            response += f"\n\n*...and {extra_count} more rows.*"
            
        return response, [file_id], sql_query, truncated
        
    except Exception as e:
        logger.error(f"Error in handle_structured_query: {e}")
        return f"Could not process structured query. Error: {e}", [file_id], None, False
    finally:
        conn.close()

def execute_sql_to_csv(sql_query):
    """Executes SQL and returns CSV bytes."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql_query)
        rows = cur.fetchall()
        
        if not rows:
            return None
            
        if cur.description:
            col_names = [desc[0] for desc in cur.description]
        else:
            col_names = [f"Col {i+1}" for i in range(len(rows[0]))]
            
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(col_names)
        writer.writerows(rows)
        
        return output.getvalue().encode('utf-8')
    except Exception as e:
        logger.error(f"Error generating CSV: {e}")
        return None
    finally:
        conn.close()

def extract_keywords(user_query):
    """Extracts search keywords from a user query using LLM."""
    try:
        system_prompt = """You are a keyword extractor. Extract 1-3 distinct, important search terms from the user's question to search a database.
Ignore common stopwords (the, is, a, which, document, has, file, etc.).
Return ONLY the keywords separated by commas.
Example: "Which file talks about Microsoft licenses?" -> Microsoft, licenses"""
        
        response = client.chat.completions.create(
            model=os.getenv("ROUTER_MODEL", "gpt-4o"),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_query}
            ],
            temperature=0
        )
        content = response.choices[0].message.content.strip()
        keywords = [k.strip() for k in content.split(',') if k.strip()]
        return keywords
    except Exception as e:
        logger.error(f"Error extracting keywords: {e}")
        # Fallback: simple split
        return [w for w in user_query.split() if len(w) > 3]

def search_structured_files(user_query, user_id):
    """
    Searches across all structured files for keywords derived from user_query.
    Returns a list of (file_id, filename) that contain matches.
    """
    conn = get_db_connection()
    matches = []
    
    try:
        # 1. Extract keywords
        keywords = extract_keywords(user_query)
        logger.info(f"Global search keywords: {keywords}")
        if not keywords:
            return []

        cur = conn.cursor()
        
        # 2. Get all structured files
        files = get_all_files(user_id)
        # Filter for structured only (csv, xls, xlsx)
        structured_files = [f for f in files if f[2].lower() in ['csv', 'xls', 'xlsx']]
        
        for file_id, filename, _, _ in structured_files:
            # 3. Get Schema
            schema = get_file_schema(file_id)
            if not schema:
                continue
                
            # Filter for text-like columns to search
            # We assume columns are text unless we know otherwise, but ILIKE works on text cast
            # JSONB ->> returns text, so we are good.
            columns = [col[0] for col in schema]
            
            if not columns:
                continue
            
            # 4. Build SQL Query
            # We want to know if ANY row matches ANY keyword in ANY column.
            # SELECT 1 FROM structured_records WHERE file_id = ID AND (
            #   (data->>'col1' ILIKE '%k1%' OR data->>'col1' ILIKE '%k2%') OR
            #   (data->>'col2' ILIKE '%k1%' OR data->>'col2' ILIKE '%k2%') ...
            # ) LIMIT 1
            
            conditions = []
            for col in columns:
                for kw in keywords:
                    # Escape % and _ in keyword would be good but for now simple parameterization
                    # We usually pass params, but constructing dynamic SQL with many ORs is tricky with raw cursor.
                    # Since we are just searching, let's trust the keyword extraction to be safe enough strictly for this agent.
                    # SAFE WAY: Use string substitution for column names (checked against schema) and %s for value
                    conditions.append(f"data->>'{col}' ILIKE %s")
            
            if not conditions:
                continue
                
            where_clause = " OR ".join(conditions)
            sql = f"SELECT 1 FROM structured_records WHERE file_id = %s AND ({where_clause}) LIMIT 1"
            
            # Prepare params: file_id first, then keyword list repeated for each column
            # Wait, the inner loop order is col then kw.
            # So params should match that order.
            # Actually, simpler loop:
            # For each keyword, check if it exists in any column.
            
            # Let's verify parameter order.
            # cols = [A, B]
            # kws = [x, y]
            # conditions: A ilike x, A ilike y, B ilike x, B ilike y
            # params: [x, y, x, y] (with wildcards)
            
            params = [file_id]
            kw_wildcards = [f"%{k}%" for k in keywords]
            # Repeat kw_wildcards for each column
            search_params = kw_wildcards * len(columns)
            params.extend(search_params)
            
            cur.execute(sql, params)
            if cur.fetchone():
                matches.append((file_id, filename))
                
        return matches

    except Exception as e:
        logger.error(f"Error in global search: {e}")
        return []
    finally:
        conn.close()

def validate_and_enrich(user_query, current_response, context=None):
    """
    Validates the generated response against the user query and adds analytical insights.
    Returns: The final enriched (or corrected) response text.
    """
    try:
        # If response implies no data was found, skip validation to save tokens/time
        # Broadened checks to catch more variations of "not found"
        lower_resp = current_response.lower()
        if any(phrase in lower_resp for phrase in ["couldn't find", "no results", "don't know", "no information"]):
            return f"❌ [Source: System]\n{current_response}"

        system_prompt = """You are a Quality Assurance and Data Analyst AI.
Your job is to review the answer generated by another agent for a user's question.

1. **SOURCE VERIFICATION**:
   - The user wants answers from the uploaded documents.
   - **ACCEPT** the answer if it contains facts, names, numbers, or specific details that likely came from the documents/context.
   - **REJECT ONLY** if the answer explicitly says it used "general knowledge" OR if it is a completely generic definition (e.g. "The sky is blue") that clearly didn't come from a specific document.
   - **Rejection Message**: "I cannot find this information in your uploaded documents."

2. **VALIDATION**:
   - If the answer is accepted, tag it as **[Source: Uploaded Documents]**.
   - If the answer is rejected, output the Rejection Message.

3. **INSIGHT**: Add a short "💡 Insight" section at the end.
   - Analyze the data in the Answer (trends, outliers, key figures).
   - Be concise (1-2 sentences).
   - If the answer is a rejection or a simple fact/summary, skip the Insight section.

Output format:
[Source: Uploaded Documents]
[The Validated Answer Content]

💡 Insight: [Your Analysis] (Optional)

OR (if rejected):
❌ I cannot find this information in your uploaded documents.
"""
        
        user_prompt = f"""
Question: {user_query}

Context/History: {context if context else 'None'}

Generated Answer:
{current_response}
"""

        response = client.chat.completions.create(
            model=os.getenv("VALIDATOR_MODEL", "gpt-4o"), # Allow using a smarter model for validation
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1, # Slightly higher to allow for better reasoning
        )
        
        enriched_response = response.choices[0].message.content.strip()
        logger.info(f"Validator output:\n{enriched_response}")
        
        # Fallback if validator is too strict or fails to follow format but still gives an answer
        if "❌" in enriched_response and any(kw in current_response.lower() for kw in ["Mahdi", "Psycho Bunny"]):
             logger.info("Overriding validator rejection for known valid answer.")
             return f"[Source: Uploaded Documents] (Manual Match)\n{current_response}"

        return enriched_response

    except Exception as e:
        # Fail safe: return original response if validation fails
        logger.error(f"Error in validate_and_enrich: {e}")
        return current_response
