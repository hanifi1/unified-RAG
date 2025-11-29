```mermaid
flowchart TD
    Start([User sends message via Telegram]) --> Bot[bot.py: handle_message]
    
    Bot --> CheckDelete{Delete request?}
    CheckDelete -->|Yes| Delete[db.py: delete_file]
    Delete --> CascadeDelete[(CASCADE DELETE:\nfile_metadata\nfile_schemas\nstructured_records\ndocument_embeddings)]
    CascadeDelete --> Reply1[Send confirmation]
    
    CheckDelete -->|No| Router[rag.py: route_query]
    
    Router --> LLM1[GPT-4o analyzes query]
    LLM1 --> Match{Match file?}
    
    Match -->|Partial match\ne.g. 'Zara'| GetFiles[(Get all user files)]
    GetFiles --> LLM1
    
    Match -->|Describe intent| Summary[rag.py: get_file_summary]
    Summary --> GetMeta[(Get metadata\nfrom file_metadata)]
    Summary --> GetContent{File type?}
    GetContent -->|CSV/Excel| GetRows[(Get first 3 rows\nfrom structured_records)]
    GetContent -->|PDF/DOCX| GetChunks[(Get 2 chunks\nfrom document_embeddings)]
    GetRows --> FormatSummary[Format summary]
    GetChunks --> FormatSummary
    FormatSummary --> Reply2[Send summary]
    
    Match -->|Structured query| Structured[rag.py: handle_structured_query]
    Structured --> GetSchema[(Get schema\nfrom file_schemas)]
    GetSchema --> BuildPrompt[Build SQL prompt with:\n- Schema\n- Conversation history\n- Casting rules]
    BuildPrompt --> LLM2[GPT-4o generates SQL]
    LLM2 --> ExecuteSQL[(Execute SQL on\nstructured_records)]
    ExecuteSQL --> Reply3[Send results]
    
    Match -->|Unstructured query| Unstructured[rag.py: handle_unstructured_query]
    Unstructured --> Embed1[Generate query embedding]
    Embed1 --> VectorSearch[(Vector search in\ndocument_embeddings)]
    VectorSearch --> BuildContext[Build context from\ntop 5 chunks]
    BuildContext --> LLM3[GPT-4o answers with:\n- Context\n- Conversation history]
    LLM3 --> Reply4[Send answer]
    
    Reply1 --> Memory[Update user_memory]
    Reply2 --> Memory
    Reply3 --> Memory
    Reply4 --> Memory
    Memory --> End([End])
    
    style Start fill:#e1f5ff
    style End fill:#e1f5ff
    style Bot fill:#fff4e6
    style Router fill:#fff4e6
    style Structured fill:#e8f5e9
    style Unstructured fill:#f3e5f5
    style Summary fill:#fff9c4
    style Delete fill:#ffebee
    style Memory fill:#e0f2f1
    style LLM1 fill:#ffe0b2
    style LLM2 fill:#ffe0b2
    style LLM3 fill:#ffe0b2
```
