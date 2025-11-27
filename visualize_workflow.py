from graphviz import Digraph

def generate_rag_diagram():
    dot = Digraph(comment='RAG Dataflow', format='pdf')
    dot.attr(rankdir='TB')

    # Nodes
    dot.node('User', 'User (Telegram)', shape='ellipse', style='filled', fillcolor='#ff99ff')
    dot.node('Bot', 'Telegram Bot (bot.py)', shape='box')
    
    with dot.subgraph(name='cluster_Core_Logic') as c:
        c.attr(label='Core Logic')
        c.node('Processor', 'File Processor (processor.py)')
        c.node('RAG', 'RAG Engine (rag.py)')
        c.node('DB_Interface', 'DB Interface (db.py)')

    with dot.subgraph(name='cluster_Database') as c:
        c.attr(label='PostgreSQL', style='filled', fillcolor='#ccccff')
        c.node('Meta', 'Metadata Table')
        c.node('Struct', 'Structured Data (JSONB)')
        c.node('Vector', 'Vector Store (pgvector)')

    dot.node('LLM', 'OpenAI API (GPT-4 & Embeddings)', shape='box', style='filled', fillcolor='#ffff99')

    # Data Ingestion Flow
    dot.edge('User', 'Bot', label='Upload File')
    dot.edge('Bot', 'Processor', label='File Path')
    dot.edge('Processor', 'DB_Interface', label='Extract Text/Data')
    dot.edge('DB_Interface', 'Meta', label='Save Metadata')

    # Branching based on file type
    dot.edge('Processor', 'DB_Interface', label='Structured (CSV/XLS)')
    dot.edge('DB_Interface', 'Struct', label='Save Rows')

    dot.edge('Processor', 'RAG', label='Unstructured (PDF/DOCX)')
    dot.edge('RAG', 'LLM', label='Generate Embeddings')
    dot.edge('LLM', 'RAG', label='Embeddings')
    dot.edge('RAG', 'DB_Interface', label='Save Vectors')
    dot.edge('DB_Interface', 'Vector', label='Store')

    # RAG Workflow (Query)
    dot.edge('User', 'Bot', label='Ask Question')
    dot.edge('Bot', 'RAG', label='Query')

    # Unstructured Query
    dot.edge('RAG', 'LLM', label='1. Embed Query')
    dot.edge('LLM', 'RAG', label='Vector')
    dot.edge('RAG', 'DB_Interface', label='2. Search Similar')
    dot.edge('DB_Interface', 'Vector', label='Select Top K')
    dot.edge('Vector', 'RAG', label='Context Chunks')
    dot.edge('RAG', 'LLM', label='3. Generate Answer (Context)')
    dot.edge('LLM', 'RAG', label='Answer')

    # Structured Query
    dot.edge('RAG', 'LLM', label='1. Generate SQL')
    dot.edge('LLM', 'RAG', label='SQL Query')
    dot.edge('RAG', 'DB_Interface', label='2. Execute SQL')
    dot.edge('DB_Interface', 'Struct', label='Query')
    dot.edge('Struct', 'RAG', label='Results')

    # Response
    dot.edge('RAG', 'Bot', label='Final Answer')
    dot.edge('Bot', 'User', label='Reply')

    return dot

if __name__ == "__main__":
    try:
        dot = generate_rag_diagram()
        output_filename = 'rag_dataflow'
        dot.render(output_filename, view=False)
        print(f"Graphviz diagram generated: {output_filename}.pdf")
        
        # Also render PNG
        dot.format = 'png'
        dot.render(output_filename, view=False)
        print(f"Graphviz diagram generated: {output_filename}.png")
        
    except Exception as e:
        print(f"Error generating graph: {e}")
        print("Ensure Graphviz is installed on your system (e.g., 'brew install graphviz').")
