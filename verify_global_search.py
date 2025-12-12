import os
import sys
from unittest.mock import MagicMock

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

# Mock DB
sys.modules['db'] = MagicMock()
from db import get_all_files, get_file_schema, get_db_connection

# Mock OpenAI
sys.modules['openai'] = MagicMock()
import openai

# Import rag
import rag

# Set dummy API key
os.environ["OPENAI_API_KEY"] = "fake"

def test_global_search():
    user_id = 123
    
    # Mock extract_keywords to return deterministic results
    rag.extract_keywords = MagicMock(return_value=["Microsoft", "license"])
    
    # Mock DB files
    # ID 1: GoDaddy (Structured)
    # ID 2: PDF (Unstructured, should be ignored by this function)
    mock_files = [
        (1, "GoDaddy.xlsx", "xlsx", None),
        (2, "Manual.pdf", "pdf", None)
    ]
    get_all_files.return_value = mock_files
    
    # Mock Schema for File 1
    get_file_schema.return_value = [("Product", "TEXT"), ("Description", "TEXT")]
    
    # Mock Database Cursor and Query Execution
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    get_db_connection.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    
    # Simulate finding a match
    # fetchone returns a value (truthy)
    mock_cur.fetchone.return_value = (1,)
    
    print("Testing search_structured_files...")
    results = rag.search_structured_files("Which document has Microsoft license?", user_id)
    print(f"Results: {results}")
    
    assert len(results) == 1
    assert results[0] == (1, "GoDaddy.xlsx")
    
    # Verify SQL construction
    call_args = mock_cur.execute.call_args
    sql = call_args[0][0]
    print(f"Generated SQL: {sql}")
    
    # Check if SQL contains expected ILIKE clauses
    # We look for ILIKE %s and look coverage of columns
    expected_snippets = [
        "data->>'Product' ILIKE %s",
        "data->>'Description' ILIKE %s"
    ]
    for snippet in expected_snippets:
        assert snippet in sql
        
    print("PASS")

if __name__ == "__main__":
    test_global_search()
