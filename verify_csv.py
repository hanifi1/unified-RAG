import os
import sys
import io
import csv
from unittest.mock import MagicMock

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

# Mock DB and OpenAI
sys.modules['db'] = MagicMock()
sys.modules['openai'] = MagicMock()
from db import get_db_connection

# Mock rag imports that depend on real DB/OpenAI
sys.modules['rag'] = MagicMock()
# But we want to test the REAL execute_sql_to_csv function.
# So we must import it specifically or redefine it here if we can't easily partially mock module.
# Let's try to import the function from rag after mocking dependencies it imports.
# Actually, since we mocked 'rag' above as a module, we can't import FROM it unless we unmock it.
# We should rely on 'db' mock being sufficient if 'rag' imports 'db'.

# Let's clean up sys.modules for rag so we can import the real one.
del sys.modules['rag']
# But rag imports openai and db. We mocked those.
import rag

# Set dummy API key
os.environ["OPENAI_API_KEY"] = "fake"

def test_csv_generation():
    print("Testing execute_sql_to_csv...")
    
    # Mock DB connection and cursor
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    rag.get_db_connection = MagicMock(return_value=mock_conn)
    mock_conn.cursor.return_value = mock_cur
    
    # Setup mock data associated with cursor
    mock_cur.description = [("Name", None), ("Age", None), ("City", None)]
    mock_rows = [
        ("Alice", 30, "New York"),
        ("Bob", 25, "London"),
        ("Charlie", 35, "Paris")
    ]
    mock_cur.fetchall.return_value = mock_rows
    
    sql_query = "SELECT * FROM dummy"
    
    # Execute
    csv_bytes = rag.execute_sql_to_csv(sql_query)
    
    # Verify basics
    assert csv_bytes is not None
    assert isinstance(csv_bytes, bytes)
    
    # Decode and parse CSV
    csv_text = csv_bytes.decode('utf-8')
    print("Generated CSV Content:")
    print(csv_text)
    
    f = io.StringIO(csv_text)
    reader = csv.reader(f)
    header = next(reader)
    rows = list(reader)
    
    assert header == ["Name", "Age", "City"]
    assert len(rows) == 3
    assert rows[0] == ["Alice", "30", "New York"]
    
    print("PASS")

if __name__ == "__main__":
    test_csv_generation()
