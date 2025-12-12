import os
import sys
from unittest.mock import MagicMock

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

from db import get_db_connection

def inspect_schema():
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        print("--- File Metadata ---")
        cur.execute("SELECT id, filename, file_type FROM file_metadata")
        files = cur.fetchall()
        for f in files:
            print(f"File: {f}")
            
        print("\n--- Schemas ---")
        for f in files:
            file_id = f[0]
            print(f"\nSchema for File ID {file_id}:")
            cur.execute("SELECT column_name, data_type FROM file_schemas WHERE file_id = %s", (file_id,))
            schema = cur.fetchall()
            for col in schema:
                print(f"  {col[0]}: {col[1]}")
                
            print("\n  Sample Data (First Row):")
            cur.execute("SELECT data FROM structured_records WHERE file_id = %s LIMIT 1", (file_id,))
            row = cur.fetchone()
            if row:
                print(f"  {row[0]}")
                
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    inspect_schema()
