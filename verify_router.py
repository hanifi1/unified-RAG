import os
import sys
from unittest.mock import MagicMock, patch

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

# Mock the database function
sys.modules['db'] = MagicMock()
from db import get_all_files

# Set dummy API key to avoid import error
os.environ["OPENAI_API_KEY"] = "fake-key"

# Import rag
import rag

def test_router():
    # Setup mock data
    user_id = 123
    mock_files = [
        (1, "GoDaddy_Accounting.csv", "csv"),
        (2, "Project_Plan.pdf", "pdf")
    ]
    get_all_files.return_value = mock_files

    # Mock the client object INSIDE rag module
    mock_client = MagicMock()
    rag.client = mock_client
    
    # Helper to mock specific responses
    def mock_completion(content):
        mock_response = MagicMock()
        mock_response.choices[0].message.content = content
        mock_client.chat.completions.create.return_value = mock_response

    print("Test 1: Structured query with keyword")
    mock_completion("1, structured, query")
    file_id, dtype, intent = rag.route_query("How much is the subtotal per name per year in GoDaddy?", user_id)
    print(f"Result: {file_id}, {dtype}, {intent}")
    assert file_id == 1
    assert dtype == 'structured'

    print("\nTest 2: Follow up question with history")
    history = [
        {"role": "user", "content": "How much is the subtotal per name per year in GoDaddy?"},
        {"role": "assistant", "content": "Found 1 results...", "sources": [1]}
    ]
    
    # We want to verify that history IS passed to the LLM. 
    # The actual return value is determined by our mock, so this tests the plumbing, not the LLM logic (which we trust via prompt engineering).
    mock_completion("1, structured, query") 
    
    file_id, dtype, intent = rag.route_query("What about for 2024?", user_id, history=history)
    print(f"Result: {file_id}, {dtype}, {intent}")
    assert file_id == 1
    
    # Verify that the last call to create() included the history in the prompt
    call_args = mock_client.chat.completions.create.call_args
    sent_messages = call_args[1]['messages']
    system_prompt = sent_messages[0]['content']
    # Check if history is in the system prompt
    if "Recent Conversation:" in system_prompt and "Found 1 results..." in system_prompt:
        print("PASS: History was included in system prompt.")
    else:
        print("FAIL: History was NOT included in system prompt.")
        print("Prompt was:", system_prompt)
        sys.exit(1)

    print("\nTest 3: Unrelated question")
    mock_completion("None")
    file_id, dtype, intent = rag.route_query("What is the weather?", user_id)
    print(f"Result: {file_id}, {dtype}, {intent}")
    assert file_id is None

    print("\nAll tests passed!")

if __name__ == "__main__":
    test_router()
