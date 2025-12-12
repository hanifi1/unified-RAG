import sys
import os
import logging

# Add src to path
sys.path.append(os.path.join(os.getcwd(), "src"))

# Mock bot.py's user_memory and logger
import bot
from bot import clean_memory, user_memory

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_memory_cleanup():
    print("\n--- Testing Memory Cleanup ---")
    
    user_id = 12345
    file_id_to_delete = 99
    other_file_id = 100
    
    # Setup mock memory
    # Scenario:
    # 1. User asks about file 99
    # 2. Bot answers from file 99
    # 3. User asks about file 100
    # 4. Bot answers from file 100
    # 5. User asks about file 99 again
    # 6. Bot answers from file 99
    
    user_memory[user_id] = [
        {"role": "user", "content": "Question about file 99"},
        {"role": "assistant", "content": "Answer from file 99", "sources": [file_id_to_delete]},
        {"role": "user", "content": "Question about file 100"},
        {"role": "assistant", "content": "Answer from file 100", "sources": [other_file_id]},
        {"role": "user", "content": "Another question about file 99"},
        {"role": "assistant", "content": "Another answer from file 99", "sources": [file_id_to_delete]},
    ]
    
    print(f"Initial memory size: {len(user_memory[user_id])}")
    
    # Run cleanup
    print(f"Cleaning memory for file ID {file_id_to_delete}...")
    clean_memory(user_id, file_id_to_delete)
    
    # Verify
    final_memory = user_memory[user_id]
    print(f"Final memory size: {len(final_memory)}")
    
    # Expected: Only the middle interaction (file 100) should remain
    # The first and last interactions should be removed (both user query and bot response)
    
    assert len(final_memory) == 2
    assert final_memory[0]["content"] == "Question about file 100"
    assert final_memory[1]["content"] == "Answer from file 100"
    assert final_memory[1]["sources"] == [other_file_id]
    
    print("✅ Memory cleanup test passed!")

if __name__ == "__main__":
    try:
        test_memory_cleanup()
        print("\n🎉 All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
