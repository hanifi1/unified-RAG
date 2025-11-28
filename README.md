# Local RAG Agent with Telegram Interface

This project implements an AI agent that can ingest various file types (PDF, DOCX, TXT, CSV, Excel), store them in a PostgreSQL database (with `pgvector`), and allow users to query them via a Telegram bot.

## Features

- **File Support**: PDF, DOCX, TXT, CSV, Excel.
- **RAG (Retrieval-Augmented Generation)**: Uses OpenAI embeddings and GPT-4 to answer questions about unstructured documents.
- **Structured Data Querying**: Converts natural language questions into SQL queries for CSV/Excel files.
- **Telegram Bot**: User-friendly interface for uploading files and chatting.

## Prerequisites

- Python 3.10+
- PostgreSQL with `pgvector` extension enabled.
- OpenAI API Key.
- Telegram Bot Token.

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

## Running the Bot

Make sure your `.env` file is configured with all required credentials, then run:

```bash
# Load environment variables and run the bot
python src/bot.py
```

**Note**: The bot automatically loads environment variables from `.env` if you have `python-dotenv` installed. If not, install it:
```bash
pip install python-dotenv
```

Or manually export the variables before running:
```bash
export $(cat .env | xargs) && python src/bot.py
```

## Usage

1.  Start the bot with `/start`.
2.  Upload a file.
3.  For documents (PDF, DOCX, TXT), just ask questions.
4.  For structured files (CSV, Excel), use `/sql <file_id> <question>` to query specific data.
