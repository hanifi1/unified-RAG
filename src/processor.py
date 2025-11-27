import os
import pandas as pd
import pypdf
import docx
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def process_file(file_path, file_type):
    """
    Dispatches file processing based on file type.
    Returns:
        - For structured (csv, xlsx): List of dicts
        - For unstructured (pdf, docx, txt): List of text chunks (strings)
    """
    try:
        if file_type.lower() == 'csv':
            return process_csv(file_path)
        elif file_type.lower() in ['xls', 'xlsx']:
            return process_excel(file_path)
        elif file_type.lower() == 'pdf':
            return process_pdf(file_path)
        elif file_type.lower() == 'docx':
            return process_docx(file_path)
        elif file_type.lower() == 'txt':
            return process_txt(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
    except Exception as e:
        logger.error(f"Error processing file {file_path}: {e}")
        raise

def process_csv(file_path):
    df = pd.read_csv(file_path)
    # Convert to list of dicts, handling NaNs
    return df.where(pd.notnull(df), None).to_dict(orient='records')

def process_excel(file_path):
    df = pd.read_excel(file_path)
    return df.where(pd.notnull(df), None).to_dict(orient='records')

def process_pdf(file_path):
    text_chunks = []
    with open(file_path, 'rb') as f:
        reader = pypdf.PdfReader(f)
        for page in reader.pages:
            text = page.extract_text()
            if text:
                # Simple chunking by page for now. 
                # Can be improved with recursive character splitter if needed.
                text_chunks.append(text)
    return text_chunks

def process_docx(file_path):
    doc = docx.Document(file_path)
    text_chunks = []
    current_chunk = []
    # Group paragraphs into chunks (e.g., ~1000 chars)
    chunk_size = 1000
    current_length = 0
    
    for para in doc.paragraphs:
        text = para.text
        if not text.strip():
            continue
        
        current_chunk.append(text)
        current_length += len(text)
        
        if current_length >= chunk_size:
            text_chunks.append("\n".join(current_chunk))
            current_chunk = []
            current_length = 0
            
    if current_chunk:
        text_chunks.append("\n".join(current_chunk))
        
    return text_chunks

def process_txt(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    # Simple chunking
    chunk_size = 1000
    return [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
