import os
import pandas as pd
import numpy as np
import pypdf
import docx
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def split_text_with_overlap(text, chunk_size=1000, overlap=200):
    """Splits text into chunks with overlap."""
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += (chunk_size - overlap)
    return chunks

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
    return df.replace({np.nan: None}).to_dict(orient='records')

def process_excel(file_path):
    df = pd.read_excel(file_path)
    return df.replace({np.nan: None}).to_dict(orient='records')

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
    full_text = []
    for para in doc.paragraphs:
        if para.text.strip():
            full_text.append(para.text)
    
    # Join with newlines to preserve paragraph structure
    text = "\n".join(full_text)
    return split_text_with_overlap(text)

def process_txt(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    return split_text_with_overlap(text)
