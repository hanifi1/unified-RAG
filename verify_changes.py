import os
import sys
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add src to path
sys.path.append(os.path.join(os.getcwd(), "src"))

from db import init_db, save_file_metadata, check_file_exists, get_db_connection
from rag import handle_unstructured_query, handle_structured_query

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_file_validation():
    print("\n--- Testing File Validation ---")
    user_id = 12345
    filename = "test_validation_file.txt"
    
    # Ensure clean state
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM file_metadata WHERE filename = %s AND user_id = %s", (filename, user_id))
    conn.commit()
    conn.close()
    
    # 1. Check non-existent file
    exists, fid = check_file_exists(filename, user_id)
    print(f"Check non-existent: Exists={exists}, ID={fid}")
    assert exists is False
    
    # 2. Create file
    file_id = save_file_metadata(filename, "txt", user_id)
    print(f"Created file with ID: {file_id}")
    
    # 3. Check existing file
    exists, fid = check_file_exists(filename, user_id)
    print(f"Check existing: Exists={exists}, ID={fid}")
    assert exists is True
    assert fid == file_id
    
    print("✅ File validation test passed!")
    return file_id

def test_rag_return_format():
    print("\n--- Testing RAG Return Format ---")
    
    # We can't easily test full RAG without real embeddings/data, 
    # but we can check if the function signature returns a tuple even on error/empty
    
    # 1. Test handle_unstructured_query with empty/nonsense query
    # It should return (message, [])
    response, sources = handle_unstructured_query("nonsense_query_12345")
    print(f"Unstructured Response type: {type(response)}")
    print(f"Sources type: {type(sources)}")
    print(f"Response: {response}")
    print(f"Sources: {sources}")
    
    assert isinstance(response, str)
    assert isinstance(sources, list)
    
    # 2. Test handle_structured_query with invalid file_id
    # It should return (message, [file_id])
    file_id = 999999
    response, sources = handle_structured_query("SELECT *", file_id)
    print(f"Structured Response type: {type(response)}")
    print(f"Sources type: {type(sources)}")
    print(f"Response: {response}")
    print(f"Sources: {sources}")
    
    assert isinstance(response, str)
    assert isinstance(sources, list)
    assert sources == [file_id]
    
    print("✅ RAG return format test passed!")

if __name__ == "__main__":
    try:
        init_db()
        test_file_validation()
        test_rag_return_format()
        print("\n🎉 All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
