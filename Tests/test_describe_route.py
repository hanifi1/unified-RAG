import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from rag import route_query

# Mock user ID (replace with a valid one if needed)
USER_ID = 1479431077

print("Testing Router for 'What is document ID X'...")
print("=" * 60)

queries = [
    "what is document ID 2",
    "tell me about file 3",
    "describe document 1",
    "what is in file ID 2"
]

for q in queries:
    print(f"\nQuery: '{q}'")
    try:
        file_id, query_type = route_query(q, USER_ID)
        print(f"-> Decision: File ID: {file_id}, Type: {query_type}")
    except Exception as e:
        print(f"-> Error: {e}")

print("\n" + "=" * 60)
