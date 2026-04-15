# Local RAG Agent with Web Interface

This project implements an AI agent that can ingest various file types (PDF, DOCX, TXT, CSV, Excel), store them in a PostgreSQL database (with `pgvector`), and allow users to query them via a Telegram bot.

## Features

- **File Support**: PDF, DOCX, TXT, CSV, Excel.
- **RAG (Retrieval-Augmented Generation)**: Uses OpenAI embeddings and GPT-4 to answer questions about unstructured documents.
- **Structured Data Querying**: Converts natural language questions into SQL queries for CSV/Excel files.
- **Web Interface**: Modern, responsive web dashboard for file management and real-time chat.

## Prerequisites

- Python 3.10+
- PostgreSQL with `pgvector` extension enabled.
- OpenAI API Key.
- OpenAI API Key.

## Setup

1.  **Clone the repository**:
    ```bash
    git clone <repo_url>
    cd local_rag
    ```

2.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Environment Variables**:
    Copy `.env.example` to `.env` and fill in your keys.
    ```bash
    cp .env.example .env
    ```

4.  **Database**:
    Ensure PostgreSQL is running and the credentials in `.env` are correct.
    The bot will automatically initialize the schema on first run.

## Running the Web Interface

The project now includes a modern web interface. To run it:

1.  **Install web dependencies**:
    ```bash
    pip install fastapi uvicorn python-multipart
    ```

2.  **Start the Web Server**:
    ```bash
    export PYTHONPATH=$PYTHONPATH:$(pwd)/src
    uvicorn main:app --app-dir src --host 0.0.0.0 --port 8002
    ```

3.  **Access the UI**:
    Open your browser and navigate to `http://100.113.175.98:8002/static/index.html` (if accessing remotely via Tailscale) or `http://localhost:8002/static/index.html` (if local).

## Usage

1.  Open the Web UI.
2.  Upload a file.
3.  Ask questions directly in the chat interface.
