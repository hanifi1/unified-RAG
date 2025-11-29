import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from rag import route_query
from db import save_file_metadata, delete_file, init_db

# Mock user ID
USER_ID = 99999

print("Testing Router Partial Match...")
print("=" * 60)

# 1. Initialize DB and create dummy file
try:
    init_db()
    # Create a file named "Zara_Sales_Analysis.csv"
    file_id = save_file_metadata("Zara_Sales_Analysis.csv", "csv", USER_ID)
    print(f"   ✓ Created dummy file ID {file_id}: Zara_Sales_Analysis.csv")
except Exception as e:
    print(f"Error setting up: {e}")
    sys.exit(1)

# 2. Test Routing
queries = [
    "In Zara, what product has been sold?",
    "Show me sales for Zara",
    "Zara analysis",
    "What is the total price in the Zara file?"
]

print("\nRunning Router Tests:")
for q in queries:
    print(f"\nQuery: '{q}'")
    fid, qtype, intent = route_query(q, USER_ID)
    print(f"   -> Result: ID={fid}, Type={qtype}, Intent={intent}")
    
    if fid == file_id and qtype == 'structured':
        print("   ✅ Correctly routed to structured.")
    else:
        print("   ❌ Failed to route correctly (Expected structured).")

# Cleanup
delete_file(file_id, USER_ID)
print("\n" + "=" * 60)
