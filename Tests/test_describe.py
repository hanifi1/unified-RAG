import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from rag import route_query, get_file_summary

# Mock user ID
USER_ID = 1479431077

print("Testing Description Feature...")
print("=" * 60)

queries = [
    "what is document ID 2",
    "describe file 3",
    "tell me about document 1"
]

for q in queries:
    print(f"\nQuery: '{q}'")
    try:
        file_id, query_type, intent = route_query(q, USER_ID)
        print(f"-> Decision: File ID: {file_id}, Type: {query_type}, Intent: {intent}")
        
        if intent == 'describe' and file_id:
            print("\nGenerating Summary:")
            summary = get_file_summary(file_id)
            print("-" * 20)
            print(summary)
            print("-" * 20)
            
    except Exception as e:
        print(f"-> Error: {e}")

print("\n" + "=" * 60)
