# PDF-CHATBOT
AI PDF CHATBOT

# PDF RAG Chatbot

A full-stack PDF question-answering application using Retrieval-Augmented Generation (RAG).

## Features
- Upload multiple PDFs (up to 50MB each)
- Intelligent text chunking with overlap
- Semantic search using embeddings
- Source attribution with page numbers
- Clean, modern chat UI
- Docker support
- Persistent vector database

## Tech Stack
- **Backend**: FastAPI
- **Embeddings**: sentence-transformers (`all-MiniLM-L6-v2`)
- **Vector DB**: ChromaDB
- **LLM**: OpenAI (gpt-4o-mini)
- **Frontend**: Tailwind + HTMX

## Quick Start (Local)

1. Clone the repo
2. Create `.env` file with your OpenAI key:
   ```env
   OPENAI_API_KEY=sk-...
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the app:
   ```bash
   python main.py
   ```
5. Open http://localhost:8000

## Deployment on Railway

See the deployment guide in the conversation.

## Project Structure
```
pdf-rag-chatbot/
├── main.py
├── requirements.txt
├── Dockerfile
├── README.md
├── .gitignore
├── templates/
│   └── index.html
├── static/          (optional CSS)
└── chroma_db/       (auto-created)
```

## Design Decisions

**Chunking**: 1000 char chunks with 200 char overlap  
**Retrieval**: Top-8 semantic results  
**Prompt**: Strict context-only instruction + citation guidance

---

Made with ❤️ for the objective
