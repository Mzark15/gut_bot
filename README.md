# GutBot — AI-Powered Gut Research Assistant

GutBot is an AI-powered research assistant designed to help users explore scientific literature and obtain context-aware answers from research documents. It combines conversational AI with document retrieval to support research-oriented question answering.

## Key Features

- **Conversational AI:** Interactive chat interface for natural-language questions.
- **Research Mode:** Specialised workflow for research-oriented queries.
- **Retrieval-Augmented Generation (RAG):** Retrieves relevant document context to support responses.
- **PDF Research Ingestion:** Pipeline for processing scientific PDF documents.
- **Source Citations:** Supports document-based references in research responses.
- **Authentication:** JWT-based authentication and guest access.
- **Session Management:** Maintains separate user sessions and conversation histories.
- **Vector Search Integration:** Supports vector database integrations for semantic retrieval.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, JavaScript, CSS |
| Backend | Python, FastAPI |
| AI / LLM | Google Gemini, OpenAI client integration |
| Database | MongoDB |
| Vector Search | Milvus, Pinecone |
| Authentication | JWT |
| Document Processing | Python, PDF ingestion pipeline |
| Version Control | Git, GitHub |

## Architecture

```text
                 User
                  |
                  v
          React Frontend
             (Port 3000)
                  |
                  v
           FastAPI Backend
             (Port 8002)
                  |
        +---------+----------+
        |         |          |
        v         v          v
   Authentication  Chat    Research Mode
        |         |          |
        v         v          v
     MongoDB    LLM API   RAG Pipeline
                              |
                              v
                       PDF Processing
                              |
                              v
                       Vector Search
                       (Milvus / Pinecone)
                              |
                              v
                    Contextual Response
                    with Citations
```

## Project Structure

```text
gutbot/
│
├── Gut_bot/
│   └── app-backend/
│       └── app-backend/
│           ├── app/
│           │   ├── blueprints/
│           │   ├── clients/
│           │   ├── config/
│           │   ├── controllers/
│           │   ├── middlewares/
│           │   ├── models/
│           │   ├── services/
│           │   └── utils/
│           ├── research_ingestion/
│           ├── requirements.txt
│           └── run.py
│
├── frontend-recovered/
│   ├── public/
│   ├── src/
│   ├── package.json
│   └── package-lock.json
│
├── standalone_embed.sh
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js and npm
- MongoDB
- Google Gemini API credentials
- Milvus or Pinecone configuration, depending on the selected vector search setup

### 1. Clone the Repository

```bash
git clone https://github.com/Mzark15/gut_bot.git
cd gut_bot
```

### 2. Backend Setup

```bash
cd Gut_bot/app-backend/app-backend

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

Configure the required environment variables before starting the backend.

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend-recovered

npm install
npm start
```

The React development server is configured to run on port `3000`.

### 4. Backend Configuration

Configure the required credentials and service connections using environment variables. Never commit actual API keys, database credentials, or secret values.

Configuration may include:

- `SECRET_KEY`
- `GEMINI_API_KEY`
- `OPENAI_API_KEY`
- `MONGODB_URI`
- `PINECONE_API_KEY`

Use only the credentials required by your selected configuration.

## Research Document Ingestion

GutBot includes a PDF ingestion pipeline under:

```text
Gut_bot/app-backend/app-backend/research_ingestion/
```

The pipeline supports processing research documents for retrieval-based question answering.

Research PDFs and locally generated vector data are intentionally excluded from this repository. Add authorised research documents locally before running ingestion.

## Security

- Keep API keys and credentials in environment variables.
- Do not commit `.env` files or database credentials.
- Use secure authentication secrets.
- Avoid uploading private, confidential, or copyrighted research documents without authorisation.

## Future Improvements

- Enhanced research retrieval and ranking.
- Improved source attribution and citation handling.
- Expanded evaluation of RAG response quality.
- Scalable deployment and monitoring.
- Additional LLM and embedding provider integrations.

## Repository

GitHub: https://github.com/Mzark15/gut_bot

---

**Project:** GutBot — AI-Powered Gut Research Assistant  
**Maintainer:** [Mayur Zarkar](https://github.com/Mzark15)
