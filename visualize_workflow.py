from diagrams import Diagram, Cluster, Edge
from diagrams.onprem.database import PostgreSQL
from diagrams.onprem.client import Users
from diagrams.programming.language import Python
from diagrams.saas.chat import Telegram
from diagrams.custom import Custom
from diagrams.programming.framework import FastAPI
from diagrams.onprem.compute import Server

def generate_rag_diagram():
    """
    Generates a RAG dataflow diagram using the diagrams library with logos.
    """
    
    graph_attr = {
        "fontsize": "14",
        "bgcolor": "white",
        "pad": "0.5",
    }
    
    with Diagram("RAG Agent Dataflow", 
                 filename="rag_dataflow", 
                 show=False, 
                 direction="TB",
                 graph_attr=graph_attr):
        
        # User Interface
        user = Telegram("User\n(Telegram)")
        
        # Bot Layer
        bot = Python("Telegram Bot\n(bot.py)")
        
        # Core Logic Layer
        with Cluster("Core Processing"):
            processor = Python("File Processor\n(processor.py)")
            rag_engine = Python("RAG Engine\n(rag.py)")
            db_interface = Python("DB Interface\n(db.py)")
        
        # Database Layer
        with Cluster("PostgreSQL Database"):
            metadata_table = PostgreSQL("File Metadata")
            structured_data = PostgreSQL("Structured Data\n(JSONB)")
            vector_store = PostgreSQL("Vector Store\n(pgvector)")
        
        # External API
        openai = Server("OpenAI API\n(GPT-4 & Embeddings)")
        
        # ===== DATA INGESTION FLOW =====
        
        # File Upload
        user >> Edge(label="Upload File", color="blue") >> bot
        bot >> Edge(label="File Path", color="blue") >> processor
        
        # Metadata saving
        processor >> Edge(label="Extract Metadata", color="blue") >> db_interface
        db_interface >> Edge(label="Save", color="blue") >> metadata_table
        
        # Structured Data Path (CSV/Excel)
        processor >> Edge(label="Structured\n(CSV/XLS)", color="green") >> db_interface
        db_interface >> Edge(label="Save Rows", color="green") >> structured_data
        
        # Unstructured Data Path (PDF/DOCX/TXT)
        processor >> Edge(label="Unstructured\n(PDF/DOCX)", color="purple") >> rag_engine
        rag_engine >> Edge(label="Generate\nEmbeddings", color="purple") >> openai
        openai >> Edge(label="Embeddings", color="purple") >> rag_engine
        rag_engine >> Edge(label="Save Vectors", color="purple") >> db_interface
        db_interface >> Edge(label="Store", color="purple") >> vector_store
        
        # ===== QUERY FLOW =====
        
        # User Query
        user >> Edge(label="Ask Question", color="orange") >> bot
        bot >> Edge(label="Query", color="orange") >> rag_engine
        
        # Unstructured Query Path
        rag_engine >> Edge(label="1. Embed Query", color="red", style="dashed") >> openai
        openai >> Edge(label="Query Vector", color="red", style="dashed") >> rag_engine
        rag_engine >> Edge(label="2. Search Similar", color="red", style="dashed") >> db_interface
        db_interface >> Edge(label="Vector Search", color="red", style="dashed") >> vector_store
        vector_store >> Edge(label="Top K Chunks", color="red", style="dashed") >> rag_engine
        rag_engine >> Edge(label="3. Generate Answer", color="red", style="dashed") >> openai
        openai >> Edge(label="Answer", color="red", style="dashed") >> rag_engine
        
        # Structured Query Path
        rag_engine >> Edge(label="1. Generate SQL", color="brown", style="dotted") >> openai
        openai >> Edge(label="SQL Query", color="brown", style="dotted") >> rag_engine
        rag_engine >> Edge(label="2. Execute SQL", color="brown", style="dotted") >> db_interface
        db_interface >> Edge(label="Query", color="brown", style="dotted") >> structured_data
        structured_data >> Edge(label="Results", color="brown", style="dotted") >> rag_engine
        
        # Response
        rag_engine >> Edge(label="Final Answer", color="orange") >> bot
        bot >> Edge(label="Reply", color="orange") >> user

def generate_ingestion_diagram():
    """
    Generates a focused data ingestion workflow diagram.
    """
    
    graph_attr = {
        "fontsize": "14",
        "bgcolor": "white",
        "pad": "0.5",
    }
    
    with Diagram("Data Ingestion Workflow", 
                 filename="rag_ingestion", 
                 show=False, 
                 direction="LR",
                 graph_attr=graph_attr):
        
        user = Telegram("User")
        bot = Python("Bot")
        
        with Cluster("Processing"):
            processor = Python("Processor")
            rag = Python("RAG Engine")
            db = Python("DB Interface")
        
        with Cluster("Storage"):
            metadata = PostgreSQL("Metadata")
            structured = PostgreSQL("Structured")
            vectors = PostgreSQL("Vectors")
        
        openai = Server("OpenAI")
        
        # Flow
        user >> bot >> processor >> db >> metadata
        processor >> Edge(label="CSV/Excel") >> structured
        processor >> Edge(label="PDF/DOCX") >> rag >> openai >> rag >> db >> vectors

def generate_query_diagram():
    """
    Generates a focused query workflow diagram.
    """
    
    graph_attr = {
        "fontsize": "14",
        "bgcolor": "white",
        "pad": "0.5",
    }
    
    with Diagram("Query Workflow", 
                 filename="rag_query", 
                 show=False, 
                 direction="LR",
                 graph_attr=graph_attr):
        
        user = Telegram("User")
        bot = Python("Bot")
        
        with Cluster("RAG Processing"):
            rag = Python("RAG Engine")
            db = Python("DB Interface")
        
        with Cluster("Data Sources"):
            vectors = PostgreSQL("Vector Store")
            structured = PostgreSQL("Structured Data")
        
        openai = Server("OpenAI")
        
        # Unstructured Query Flow
        user >> bot >> rag
        rag >> Edge(label="1. Embed", color="red") >> openai
        openai >> Edge(label="Vector", color="red") >> rag
        rag >> Edge(label="2. Search", color="red") >> db >> vectors
        vectors >> Edge(label="Context", color="red") >> rag
        rag >> Edge(label="3. Generate", color="red") >> openai
        
        # Structured Query Flow
        rag >> Edge(label="1. SQL Gen", color="blue") >> openai
        openai >> Edge(label="SQL", color="blue") >> rag
        rag >> Edge(label="2. Execute", color="blue") >> db >> structured
        structured >> Edge(label="Results", color="blue") >> rag
        
        # Response
        rag >> bot >> user

if __name__ == "__main__":
    try:
        print("Generating RAG dataflow diagram...")
        generate_rag_diagram()
        print("✓ Generated: rag_dataflow.png")
        
        print("\nGenerating ingestion workflow diagram...")
        generate_ingestion_diagram()
        print("✓ Generated: rag_ingestion.png")
        
        print("\nGenerating query workflow diagram...")
        generate_query_diagram()
        print("✓ Generated: rag_query.png")
        
        print("\n✅ All diagrams generated successfully!")
        print("\nNote: The diagrams library generates PNG files by default.")
        print("If you need PDF output, you can convert the PNG files using tools like ImageMagick.")
        
    except Exception as e:
        print(f"❌ Error generating diagrams: {e}")
        print("\nMake sure you have the diagrams library installed:")
        print("  pip install diagrams")
        print("\nAnd Graphviz (system dependency):")
        print("  brew install graphviz  # macOS")
