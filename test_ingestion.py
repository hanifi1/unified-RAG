import os
import sys
from src.db import init_db, save_file_metadata, save_document_embeddings
from src.processor import process_txt
# Mocking openai for test if key not present
from unittest.mock import MagicMock

# Create a dummy file
with open("test_doc.txt", "w") as f:
    f.write("This is a test document for the RAG agent. It contains some sample text to verify ingestion.")

print("Created test_doc.txt")

# Initialize DB
try:
    init_db()
    print("Database initialized.")
except Exception as e:
    print(f"Failed to init DB: {e}")
    sys.exit(1)

# Process file
try:
    chunks = process_txt("test_doc.txt")
    print(f"Processed file. Chunks: {chunks}")
except Exception as e:
    print(f"Failed to process file: {e}")
    sys.exit(1)

# Mock embedding if no key
if not os.getenv("OPENAI_API_KEY"):
    print("No OPENAI_API_KEY found. Mocking embedding generation.")
    # Mock 1536 dim vector
    embeddings = [[0.1] * 1536 for _ in chunks]
else:
    from src.rag import generate_embedding
    print("Generating real embeddings...")
    embeddings = [generate_embedding(chunk) for chunk in chunks]

# Save to DB
try:
    file_id = save_file_metadata("test_doc.txt", "txt", 12345)
    save_document_embeddings(file_id, chunks, embeddings)
    print(f"Saved to DB. File ID: {file_id}")
except Exception as e:
    print(f"Failed to save to DB: {e}")
    sys.exit(1)

print("Verification successful!")
os.remove("test_doc.txt")
