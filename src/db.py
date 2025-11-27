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
        conn.commit()
        logger.info("Database initialized successfully.")
    except Exception as e:
        conn.rollback()
        logger.error(f"Error initializing database: {e}")
        raise
    finally:
        conn.close()

def save_file_metadata(filename, file_type, user_id):
    """Saves file metadata and returns the file_id."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO file_metadata (filename, file_type, user_id)
            VALUES (%s, %s, %s)
            RETURNING id;
            """,
            (filename, file_type, user_id)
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

def search_vectors(query_embedding, limit=5):
    """Searches for similar documents using vector similarity."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Ensure pgvector is registered
        register_vector(conn)
        
        cur.execute(
            """
            SELECT content_chunk, 1 - (embedding <=> %s) AS similarity
            FROM document_embeddings
            ORDER BY embedding <=> %s
            LIMIT %s;
            """,
            (query_embedding, query_embedding, limit)
        )
        results = cur.fetchall()
        return results
    except Exception as e:
        logger.error(f"Error searching vectors: {e}")
        return []
    finally:
        conn.close()
