#!/usr/bin/env python3
"""Test script to debug vector search issues."""

import sys
sys.path.insert(0, 'src')

from dotenv import load_dotenv
load_dotenv()

from rag import generate_embedding
from db import search_vectors

# Test query
test_query = "What is Amazon?"

print(f"Testing query: '{test_query}'")
print("=" * 60)

# Generate embedding
print("\n1. Generating embedding for query...")
try:
    query_embedding = generate_embedding(test_query)
    print(f"   ✓ Embedding generated successfully")
    print(f"   - Embedding dimension: {len(query_embedding)}")
    print(f"   - First 5 values: {query_embedding[:5]}")
except Exception as e:
    print(f"   ✗ Error generating embedding: {e}")
    sys.exit(1)

# Search vectors
print("\n2. Searching for similar vectors...")
try:
    results = search_vectors(query_embedding)
    print(f"   ✓ Search completed")
    print(f"   - Number of results: {len(results)}")
    
    if results:
        print("\n3. Results:")
        for i, (chunk, similarity) in enumerate(results, 1):
            print(f"\n   Result {i} (similarity: {similarity:.4f}):")
            print(f"   {chunk[:200]}...")
    else:
        print("\n   ⚠ No results found!")
        
except Exception as e:
    print(f"   ✗ Error searching vectors: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 60)
print("Test completed!")
