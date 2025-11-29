import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from rag import handle_unstructured_query

print("Testing Short-Term Memory...")
print("=" * 60)

# Simulate a conversation history
# User previously asked about Amazon, and bot replied.
history = [
    {"role": "user", "content": "What is Amazon's revenue?"},
    {"role": "assistant", "content": "Amazon's revenue was $574.8 billion in 2023."}
]

# New query that depends on history
query = "Is that an increase from the previous year?"

print(f"History: {history}")
print(f"New Query: '{query}'")
print("-" * 20)

try:
    # Call handle_unstructured_query with history
    # Note: This will actually query OpenAI, so it tests the prompt construction too.
    response = handle_unstructured_query(query, history=history)
    print(f"Response:\n{response}")
    
    if "increase" in response.lower() or "yes" in response.lower() or "2022" in response:
         print("\n✅ Memory seems to work (context was used).")
    else:
         print("\n⚠️ Response might not have used context correctly.")

except Exception as e:
    print(f"Error: {e}")

print("\n" + "=" * 60)
