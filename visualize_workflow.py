from diagrams import Diagram, Cluster, Edge
from diagrams.onprem.database import PostgreSQL
from diagrams.programming.language import Python
from diagrams.custom import Custom
from diagrams.onprem.client import User
from diagrams.programming.framework import FastAPI

# Note: This requires graphviz to be installed: brew install graphviz
# And the diagrams library: pip install diagrams

graph_attr = {
    "fontsize": "14",
    "bgcolor": "white",
    "pad": "0.5"
}

# Main RAG System Architecture
with Diagram("RAG System Architecture", filename="rag_architecture", show=False, direction="TB", graph_attr=graph_attr):
    user = User("Telegram User")
    
    with Cluster("Telegram Bot (bot.py)"):
        bot = Python("Message Handler")
        delete_handler = Python("Delete Handler")
        list_handler = Python("List Handler")
    
    with Cluster("Query Router (rag.py)"):
        router = Python("route_query\n(GPT-4o)")
        
    with Cluster("Query Handlers"):
        describe = Python("get_file_summary")
        structured = Python("handle_structured_query\n(Text-to-SQL)")
        unstructured = Python("handle_unstructured_query\n(Vector RAG)")
    
    with Cluster("Database (PostgreSQL + pgvector)"):
        db = PostgreSQL("Database")
        with Cluster("Tables"):
            metadata_table = PostgreSQL("file_metadata")
            schema_table = PostgreSQL("file_schemas")
            structured_table = PostgreSQL("structured_records")
            embeddings_table = PostgreSQL("document_embeddings")
    
    with Cluster("Memory System"):
        memory = Python("user_memory\n(Conversation History)")
    
    # Main flow
    user >> Edge(label="Message") >> bot
    bot >> Edge(label="Delete?") >> delete_handler
    delete_handler >> Edge(label="CASCADE DELETE") >> metadata_table
    
    bot >> Edge(label="Query") >> router
    router >> Edge(label="Describe intent") >> describe
    router >> Edge(label="Structured query") >> structured
    router >> Edge(label="Unstructured query") >> unstructured
    
    # Describe flow
    describe >> metadata_table
    describe >> structured_table
    describe >> embeddings_table
    
    # Structured flow
    structured >> schema_table
    structured >> Edge(label="Execute SQL") >> structured_table
    
    # Unstructured flow
    unstructured >> Edge(label="Vector search") >> embeddings_table
    
    # Memory
    bot >> memory
    structured >> memory
    unstructured >> memory
    
    # Database relationships
    metadata_table >> Edge(label="ON DELETE CASCADE") >> schema_table
    metadata_table >> Edge(label="ON DELETE CASCADE") >> structured_table
    metadata_table >> Edge(label="ON DELETE CASCADE") >> embeddings_table


# Data Ingestion Flow
with Diagram("Data Ingestion Flow", filename="rag_ingestion", show=False, direction="LR", graph_attr=graph_attr):
    user = User("User")
    
    with Cluster("File Upload"):
        upload = Python("handle_document")
        processor = Python("processor.py")
    
    with Cluster("Processing"):
        csv_proc = Python("process_csv/excel")
        pdf_proc = Python("process_pdf/docx")
        schema_infer = Python("Infer Schema")
        embedder = Python("generate_embedding")
    
    with Cluster("Database Storage"):
        db = PostgreSQL("Database")
        save_meta = Python("save_file_metadata")
        save_schema = Python("save_file_schema")
        save_struct = Python("save_structured_data")
        save_embed = Python("save_document_embeddings")
    
    # Flow
    user >> Edge(label="Upload file") >> upload
    upload >> processor
    
    processor >> Edge(label="CSV/Excel") >> csv_proc
    processor >> Edge(label="PDF/DOCX") >> pdf_proc
    
    csv_proc >> schema_infer
    schema_infer >> save_schema >> db
    csv_proc >> save_struct >> db
    
    pdf_proc >> embedder
    embedder >> save_embed >> db
    
    upload >> save_meta >> db


# Query Processing Flow
with Diagram("Query Processing Flow", filename="rag_query", show=False, direction="TB", graph_attr=graph_attr):
    user = User("User Query")
    
    with Cluster("Router (GPT-4o)"):
        router = Python("route_query")
        llm_router = Python("Analyze:\n- File match\n- Query type\n- Intent")
    
    with Cluster("Structured Path"):
        get_schema = Python("get_file_schema")
        build_prompt = Python("Build SQL Prompt:\n- Schema\n- History\n- Casting rules")
        gen_sql = Python("GPT-4o\nGenerate SQL")
        exec_sql = Python("Execute SQL")
    
    with Cluster("Unstructured Path"):
        gen_embed = Python("generate_embedding")
        vector_search = Python("Vector Search\n(cosine similarity)")
        build_context = Python("Build Context\n+ History")
        gen_answer = Python("GPT-4o\nAnswer")
    
    with Cluster("Describe Path"):
        get_summary = Python("get_file_summary")
        fetch_meta = Python("Fetch metadata\n+ content preview")
    
    with Cluster("Global Search Path"):
        extract_kw = Python("extract_keywords")
        global_search = Python("search_structured_files\n(Scan all CSVs)")

    with Cluster("CSV Export Path"):
        check_limit = Python("Check Truncation\n(>25 rows)")
        csv_button = Custom("Download Button", "./rag_query.png") # Placeholder icon or just node
        gen_csv = Python("execute_sql_to_csv")

    with Cluster("Validator & Insight Layer"):
        validator = Python("validate_and_enrich\n(QA + Insights)")

    db = PostgreSQL("Database")
    response = Python("Send Response")
    
    # Flow
    user >> router
    router >> llm_router
    
    # Structured
    llm_router >> Edge(label="Structured") >> get_schema
    get_schema >> db
    get_schema >> build_prompt
    build_prompt >> gen_sql
    gen_sql >> exec_sql >> db
    exec_sql >> check_limit
    
    # Structured Response Flow
    check_limit >> Edge(label="Normal Response") >> validator
    
    # CSV Flow
    check_limit >> Edge(label="If truncated") >> csv_button
    user >> Edge(label="Click Download") >> csv_button
    csv_button >> gen_csv >> db
    gen_csv >> response # CSV download bypasses validator usually

    # Unstructured
    llm_router >> Edge(label="Unstructured") >> gen_embed
    gen_embed >> vector_search >> db
    vector_search >> build_context
    build_context >> gen_answer
    gen_answer >> validator
    
    # Global Search Intersection
    # If unstructured fails or finds nothing, or as supplement
    gen_answer >> Edge(label="Fallback/Supplement") >> extract_kw
    extract_kw >> global_search >> db
    global_search >> validator
    
    # Describe
    llm_router >> Edge(label="Describe") >> get_summary
    get_summary >> fetch_meta >> db
    fetch_meta >> response # Summary is simple, maybe skip validator or add it? Let's skip for simplicity
    
    # Final Response
    validator >> response
    response >> user


print("✅ Generated 3 workflow diagrams:")
print("   - rag_architecture.png")
print("   - rag_ingestion.png")
print("   - rag_query.png")
