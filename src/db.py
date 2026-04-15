import os
import psycopg2
from psycopg2.extras import Json
from pgvector.psycopg2 import register_vector
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_db_connection():
    """Establishes a connection to the PostgreSQL database."""
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            database=os.getenv("DB_NAME", "postgres"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "postgres")
        )
        return conn
    except Exception as e:
        logger.error(f"Error connecting to database: {e}")
        raise

def init_db():
    """Initializes the database using schema.sql."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Read schema.sql
        with open("schema.sql", "r") as f:
            schema_sql = f.read()
        cur.execute(schema_sql)
        
        # database migration: ensure file_size column exists
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name='file_metadata' AND column_name='file_size'")
        if not cur.fetchone():
            logger.info("Migrating database: Adding file_size column to file_metadata")
            cur.execute("ALTER TABLE file_metadata ADD COLUMN file_size BIGINT")

        conn.commit()
        logger.info("Database initialized successfully.")
    except Exception as e:
        conn.rollback()
        logger.error(f"Error initializing database: {e}")
        raise
    finally:
        conn.close()

def save_file_metadata(filename, file_type, user_id, file_size=None):
    """Saves file metadata and returns the file_id."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO file_metadata (filename, file_type, user_id, file_size)
            VALUES (%s, %s, %s, %s)
            RETURNING id;
            """,
            (filename, file_type, user_id, file_size)
        )
        file_id = cur.fetchone()[0]
        conn.commit()
        return file_id
    except Exception as e:
        conn.rollback()
        logger.error(f"Error saving metadata: {e}")
        raise
    finally:
        conn.close()

def check_file_exists(filename, user_id):
    """
    Checks if a file with the given filename and user_id already exists.
    Returns: (exists: bool, file_id: int or None, file_size: int or None)
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        if user_id is not None:
            cur.execute(
                "SELECT id, file_size FROM file_metadata WHERE filename = %s AND user_id = %s",
                (filename, user_id)
            )
        else:
            cur.execute(
                "SELECT id, file_size FROM file_metadata WHERE filename = %s",
                (filename,)
            )
        result = cur.fetchone()
        if result:
            return True, result[0], result[1]
        return False, None, None
    except Exception as e:
        logger.error(f"Error checking file existence: {e}")
        return False, None, None
    finally:
        conn.close()

def get_all_files(user_id=None):
    """Retrieves all uploaded files, optionally filtered by user_id."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        if user_id:
            cur.execute(
                """
                SELECT id, filename, file_type, upload_date
                FROM file_metadata
                WHERE user_id = %s
                ORDER BY upload_date DESC;
                """,
                (user_id,)
            )
        else:
            cur.execute(
                """
                SELECT id, filename, file_type, upload_date
                FROM file_metadata
                ORDER BY upload_date DESC;
                """
            )
        results = cur.fetchall()
        return results
    except Exception as e:
        logger.error(f"Error retrieving files: {e}")
        return []
    finally:
        conn.close()

def delete_file(file_id, user_id):
    """Deletes a file and all associated data."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Check if file exists and belongs to user
        if user_id is not None:
            cur.execute(
                "SELECT filename FROM file_metadata WHERE id = %s AND user_id = %s",
                (file_id, user_id)
            )
        else:
            cur.execute(
                "SELECT filename FROM file_metadata WHERE id = %s",
                (file_id,)
            )
        result = cur.fetchone()
        
        if not result:
            return False, "File not found or access denied."
            
        filename = result[0]
        
        # Delete file (CASCADE will handle related data)
        cur.execute(
            "DELETE FROM file_metadata WHERE id = %s",
            (file_id,)
        )
        conn.commit()
        logger.info(f"Deleted file {file_id} ({filename})")
        return True, f"File '{filename}' (ID: {file_id}) has been deleted."
        
    except Exception as e:
        conn.rollback()
        logger.error(f"Error deleting file: {e}")
        return False, f"Error deleting file: {e}"
    finally:
        conn.close()

def save_structured_data(file_id, data_rows):
    """Saves structured data (list of dicts) to the database."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        args_list = [
            (file_id, i, Json(row)) for i, row in enumerate(data_rows)
        ]
        # Use executemany for batch insertion
        cur.executemany(
            """
            INSERT INTO structured_records (file_id, row_index, data)
            VALUES (%s, %s, %s);
            """,
            args_list
        )
        conn.commit()
        logger.info(f"Saved {len(data_rows)} structured records for file {file_id}.")
    except Exception as e:
        conn.rollback()
        logger.error(f"Error saving structured data: {e}")
        raise
    finally:
        conn.close()

def save_document_embeddings(file_id, chunks, embeddings):
    """Saves document chunks and their embeddings."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Ensure pgvector is registered if needed, though usually handled by extension
        # register_vector(conn) 
        
        args_list = [
            (file_id, chunk, embedding) for chunk, embedding in zip(chunks, embeddings)
        ]
        cur.executemany(
            """
            INSERT INTO document_embeddings (file_id, content_chunk, embedding)
            VALUES (%s, %s, %s);
            """,
            args_list
        )
        conn.commit()
        logger.info(f"Saved {len(chunks)} embeddings for file {file_id}.")
    except Exception as e:
        conn.rollback()
        logger.error(f"Error saving embeddings: {e}")
        raise
    finally:
        conn.close()

def search_vectors(query_embedding, limit=10):
    """Searches for similar documents using vector similarity."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Ensure pgvector is registered
        register_vector(conn)
        
        # Convert the embedding list to a string format that PostgreSQL can cast to vector
        # pgvector expects the embedding to be properly registered
        cur.execute(
            """
            SELECT content_chunk, 1 - (embedding <=> %s::vector) AS similarity, file_id
            FROM document_embeddings
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
            """,
            (query_embedding, query_embedding, limit)
        )
        results = cur.fetchall()
        logger.info(f"Vector search returned {len(results)} results")
        return results
    except Exception as e:
        logger.error(f"Error searching vectors: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return []
    finally:
        conn.close()

def save_file_schema(file_id, schema_info):
    """
    Saves the schema (column names and types) for a file.
    schema_info: List of tuples (column_name, data_type) or dicts
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        args_list = [
            (file_id, col, dtype) for col, dtype in schema_info
        ]
        cur.executemany(
            """
            INSERT INTO file_schemas (file_id, column_name, data_type)
            VALUES (%s, %s, %s);
            """,
            args_list
        )
        conn.commit()
        logger.info(f"Saved schema for file {file_id}.")
    except Exception as e:
        conn.rollback()
        logger.error(f"Error saving file schema: {e}")
        raise
    finally:
        conn.close()

def get_file_schema(file_id):
    """Retrieves the schema for a file."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT column_name, data_type
            FROM file_schemas
            WHERE file_id = %s;
            """,
            (file_id,)
        )
        results = cur.fetchall()
        return results
    except Exception as e:
        logger.error(f"Error retrieving file schema: {e}")
        return []
    finally:
        conn.close()
def log_interaction(user_id, user_query, bot_response, source_ids=None, query_type=None):
    """Logs a user interaction and bot response."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Convert list of source IDs to a comma-separated string if provided
        sources_str = ",".join(map(str, source_ids)) if source_ids else None
        
        cur.execute(
            """
            INSERT INTO conversation_logs (user_id, user_query, bot_response, source_ids, query_type)
            VALUES (%s, %s, %s, %s, %s);
            """,
            (user_id, user_query, bot_response, sources_str, query_type)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Error logging interaction: {e}")
    finally:
        conn.close()
