# 🤖 MattGPT RAG Agent - Telegram User Guide

Welcome to the **MattGPT RAG Agent**! This bot allows you to upload documents and structured data files to a private server and interact with them using natural language.

## 🔗 How to Join
You can start interacting with the bot immediately via Telegram:
👉 **[@Mattgpt_ai_bot](https://t.me/Mattgpt_ai_bot)**

---

## 🚀 Getting Started

1.  **Start the Bot**: Click the **START** button or type `/start`.
2.  **Upload a File**: Simply drag and drop or attach a file to the chat.
    -   **Documents**: DOCX, TXT.
    -   **Structured Data**: CSV, Excel (XLS, XLSX).
3.  **Wait for Processing**: The bot will notify you once it has indexed your file (generating embeddings for documents or mapping schemas for spreadsheets).

---

## ❓ How to Use

### 1. Chatting with Documents (RAG)
For DOCX or TXT files, you can just ask questions normally.
-   *Example*: "What are the main findings in the financial report I just uploaded?"
-   *Example*: "Can you summarize the contract terms?"

### 2. Querying Spreadsheets (Smart SQL)
For CSV or Excel files, the bot uses **Smart SQL** to find precise answers.
-   **Command**: `/sql <file_id> <your_question>`
-   *Example*: `/sql 5 Which category had the highest sales in October?`
-   **Tip**: You can also ask natural language questions without the command, and the bot will attempt to route it to the correct file automatically!

### 3. File Summarization
Ask the bot to describe a file to get a quick overview and data preview.
-   *Example*: "Tell me about file ID 3."
-   *Example*: "Describe the Zara Sales Analysis spreadsheet."

---

## 📂 Managing Your Data

-   **List Files**: Type `/list` to see all files currently stored in the database. Each file has a unique **ID** used for specific queries.
-   **Delete a File**:
    -   Use the command: `/delete <file_id>`
    -   Or ask naturally: "Delete file 5" or "Remove the document with ID 10."

---

## 🛠 Supported File Formats
| Format | Usage |
| :--- | :--- |
| **DOCX** | Word documents, contracts, notes. |
| **TXT** | Plain text files, logs. |
| **CSV** | Spreadsheets, database exports. |
| **Excel** | Complex spreadsheets (.xls, .xlsx). |

---

## 🔒 Privacy & Availability
- **Publicly Available**: As a Telegram bot, anyone can find and message it at `@Mattgpt_ai_bot`.
- **User Separation**: The bot stores data associated with your unique Telegram ID. While you can see a list of files in the system, the RAG and SQL kernels prioritize the context of your specific uploads.

*END*
