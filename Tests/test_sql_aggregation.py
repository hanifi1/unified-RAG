import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from db import init_db, save_file_metadata, save_file_schema, delete_file, save_structured_data
from rag import handle_structured_query

# Mock user ID
USER_ID = 987654321

print("Testing SQL Aggregation...")
print("=" * 60)

# 1. Initialize DB
try:
    init_db()
except Exception as e:
    print(f"Error initializing DB: {e}")
    sys.exit(1)

# 2. Create a dummy file with numeric data stored as strings (JSON default)
try:
    file_id = save_file_metadata("sales_data.csv", "csv", USER_ID)
    
    # Schema
    schema_info = [
        ("Product", "TEXT"),
        ("Price", "INTEGER"), # Even if schema says INTEGER, JSON stores it as is.
        ("Quantity", "INTEGER")
    ]
    save_file_schema(file_id, schema_info)
    
    # Data - Note: In JSON, numbers might be stored as numbers or strings depending on parsing.
    # But the issue is often that ->> operator returns TEXT regardless.
    data = [
        {"Product": "Apple", "Price": 100, "Quantity": 2},
        {"Product": "Banana", "Price": 50, "Quantity": 10},
        {"Product": "Cherry", "Price": 200, "Quantity": 1}
    ]
    save_structured_data(file_id, data)
    print(f"   ✓ Created test file {file_id} with data")

    # 3. Test Aggregation Query
    query = "What is the total price of all items?"
    print(f"\nQuery: '{query}'")
    
    response = handle_structured_query(query, file_id)
    print(f"Response:\n{response}")
    
    # Expected: Sum of Price (100+50+200 = 350) or Sum of Price*Quantity? 
    # "Total price" usually implies sum of price column.
    
    if "350" in response:
        print("\n✅ Aggregation successful (Sum of Price)")
    elif "None" in response:
        print("\n❌ Aggregation failed (Returned None)")
    else:
        print("\n⚠️ Check the result manually.")

except Exception as e:
    print(f"Error: {e}")

# Cleanup
delete_file(file_id, USER_ID)
print("\n" + "=" * 60)
