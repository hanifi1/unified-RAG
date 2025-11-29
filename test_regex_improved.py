import re

def test_regex(query):
    lower_query = query.lower()
    # Improved regex: allow multiple filler words
    # Matches "delete" followed by optional words like "file", "doc", "id", "number", then a digit
    match = re.search(r'(?:delete|remove)\s+(?:(?:file|document|doc|id|number|no\.?|#)\s*)*(\d+)', lower_query)
    if match:
        print(f"Query: '{query}' -> MATCH: ID {match.group(1)}")
    else:
        print(f"Query: '{query}' -> NO MATCH")

print("Testing Improved Regex...")
print("=" * 40)

test_cases = [
    "delete file 1",
    "delete document 2",
    "delete document ID 3",  # This failed before
    "remove doc id 4",
    "delete ID 5",
    "delete 6",
    "remove file number 7",
    "delete #8",
    "can you delete file 9 please",
    "delete something else",
    "what documents do you have"
]

for t in test_cases:
    test_regex(t)

print("=" * 40)
