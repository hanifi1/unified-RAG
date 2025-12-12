import sys
import os
import logging

# Add src to path
sys.path.append(os.path.join(os.getcwd(), "src"))

from processor import split_text_with_overlap
from db import search_vectors

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_chunk_overlap():
    print("\n--- Testing Chunk Overlap ---")
    
    text = "0123456789" * 20  # 200 characters
    # Chunk size 50, overlap 10
    # Expected chunks:
    # 1. 0-50
    # 2. 40-90 (start += 40)
    # 3. 80-130
    # 4. 120-170
    # 5. 160-200 (partial)
    
    chunks = split_text_with_overlap(text, chunk_size=50, overlap=10)
    
    print(f"Text length: {len(text)}")
    print(f"Number of chunks: {len(chunks)}")
    
    for i, chunk in enumerate(chunks):
        print(f"Chunk {i}: len={len(chunk)} content={chunk[:10]}...{chunk[-10:]}")
        
    assert len(chunks) == 5
    assert len(chunks[0]) == 50
    assert len(chunks[1]) == 50
    assert chunks[1].startswith(chunks[0][-10:]) # Overlap check
    
    print("✅ Chunk overlap test passed!")

def test_db_limit_update():
    print("\n--- Testing DB Search Limit ---")
    import inspect
    sig = inspect.signature(search_vectors)
    limit_param = sig.parameters['limit']
    default_limit = limit_param.default
    
    print(f"Default limit for search_vectors: {default_limit}")
    assert default_limit == 10
    
    print("✅ DB limit update test passed!")

if __name__ == "__main__":
    try:
        test_chunk_overlap()
        test_db_limit_update()
        print("\n🎉 All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
