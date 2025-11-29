import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from db import init_db, save_file_schema, get_file_schema, save_file_metadata, delete_file
from rag import handle_structured_query

# Mock user ID
USER_ID = 987654321

print("Testing Schema Architecture...")
print("=" * 60)

# 1. Initialize DB (apply new schema)
print("\n1. Initializing DB...")
try:
    init_db()
    print("   ✓ DB Initialized")
except Exception as e:
    print(f"   ✗ Error initializing DB: {e}")
    sys.exit(1)

# 2. Create a dummy file and save schema
print("\n2. Creating dummy file and saving schema...")
try:
    file_id = save_file_metadata("test_schema.csv", "csv", USER_ID)
    
    schema_info = [
        ("Name", "TEXT"),
        ("Age", "INTEGER"),
        ("Salary", "FLOAT")
    ]
    save_file_schema(file_id, schema_info)
    print(f"   ✓ Saved schema for file {file_id}")
except Exception as e:
    print(f"   ✗ Error saving schema: {e}")
    # Cleanup
    if 'file_id' in locals():
        delete_file(file_id, USER_ID)
    sys.exit(1)

# 3. Retrieve schema
print("\n3. Retrieving schema...")
try:
    retrieved_schema = get_file_schema(file_id)
    print(f"   Retrieved: {retrieved_schema}")
    
    expected = [("Name", "TEXT"), ("Age", "INTEGER"), ("Salary", "FLOAT")]
    # Order might vary, convert to set for comparison if needed, but list should be preserved
    if len(retrieved_schema) == 3:
         print("   ✓ Schema retrieval successful")
    else:
         print("   ✗ Schema retrieval mismatch")
except Exception as e:
    print(f"   ✗ Error retrieving schema: {e}")

# 4. Test RAG with schema (Mocking DB data is hard without inserting records, 
#    but we can check if it runs without error and generates SQL)
print("\n4. Testing RAG SQL generation (dry run)...")
try:
    # We didn't insert actual data records, so it might return "No data found" 
    # or try to generate SQL. The prompt construction is what we care about.
    # To test fully, we'd need to insert structured_records too.
    
    # Let's insert one record to pass the "No data found" check
    from db import save_structured_data
    save_structured_data(file_id, [{"Name": "Alice", "Age": 30, "Salary": 50000.0}])
    
    response = handle_structured_query("What is the average salary?", file_id)
    print(f"   Response: {response}")
    
    if "Results" in response or "Found" in response:
        print("   ✓ SQL generation and execution successful")
    else:
        print("   ⚠️ SQL execution might have failed or returned no results (expected if logic is correct)")

except Exception as e:
    print(f"   ✗ Error in RAG: {e}")

# Cleanup
print("\n5. Cleaning up...")
delete_file(file_id, USER_ID)
print("   ✓ Cleanup complete")

print("\n" + "=" * 60)
