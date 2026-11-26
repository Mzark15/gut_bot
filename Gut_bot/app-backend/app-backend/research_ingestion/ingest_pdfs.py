import hashlib
import os
import re
import time
from collections import deque
from pathlib import Path

import pymupdf
from google import genai
from google.genai import types
from pymilvus import (
    connections, FieldSchema, CollectionSchema,
    DataType, Collection, utility
)

from app.config.config import settings


# Configuration
PDF_DIR = Path(__file__).parent / "pdfs"
COLLECTION_NAME = "gutbot_research_test_v2"

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSION = 1536

CHUNK_SIZE = 350
CHUNK_OVERLAP = 60
BATCH_SIZE = 2

TOKEN_LIMIT_PER_MINUTE = 24000
TOKEN_WINDOW_SECONDS = 60



def extract_pdf_chunks():
    records = []
    selected_pdf = os.getenv("PDF_NAME")

    if selected_pdf:
        pdf_path = PDF_DIR / selected_pdf
        if not pdf_path.is_file() or pdf_path.suffix.lower() != ".pdf":
            raise RuntimeError(f"Selected PDF not found: {pdf_path}")
        pdf_files = [pdf_path]
    else:
        pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    if not pdf_files:
        raise RuntimeError(f"No PDF files found in {PDF_DIR}")


    def find_reference_heading(text):
        heading_pattern = re.compile(
            r"(?i)\b(?:"
            r"references(?:[ \t]+and[ \t]+notes)?"
            r"|bibliography"
            r"|literature[ \t]+cited"
            r"|r[ \t]*e[ \t]*f[ \t]*e[ \t]*r[ \t]*e"
            r"[ \t]*n[ \t]*c[ \t]*e[ \t]*s"
            r")\b"
        )

        for match in heading_pattern.finditer(text):
            following = text[match.end():match.end() + 1500].lstrip()

            # Numbered bibliography: "1. Author..." or "1) Author..."
            numbered_entry = re.match(
                r"\d{1,3}(?:[.)])?\s+[A-Z]",
                following
            )

            # Author-first bibliography: "Agans R, ..." or "Adamer, M. F."
            author_entry = re.match(
                r"[A-Z][A-Za-z'’.-]+"
                r"(?:,\s*[A-Z]\.|\s+[A-Z](?:,|\s))",
                following
            )

            has_publication_year = bool(
                re.search(r"\b(?:19|20)\d{2}\b", following[:1000])
            )

            if numbered_entry or (author_entry and has_publication_year):
                return match.start()

        return None

    for pdf_path in pdf_files:
        print(f"Reading: {pdf_path.name}")

        document_id = hashlib.sha256(
            pdf_path.read_bytes()
        ).hexdigest()

        in_references = False
        document_chunk_index = 0

        with pymupdf.open(pdf_path) as pdf:
            for page_number, page in enumerate(pdf, start=1):
                if in_references:
                    continue

                text = page.get_text("text")
                if not text.strip():
                    continue

                reference_start = find_reference_heading(text)

                if reference_start is not None:
                    text = text[:reference_start]
                    in_references = True
                    print(
                        f"References section found: "
                        f"{pdf_path.name}, page {page_number}"
                    )

                text = re.sub(r"\s+", " ", text).strip()

                if not text:
                    continue

                words = text.split()
                step = CHUNK_SIZE - CHUNK_OVERLAP

                for chunk_start in range(0, len(words), step):
                    chunk_words = words[
                        chunk_start:chunk_start + CHUNK_SIZE
                    ]

                    if not chunk_words:
                        break

                    records.append({
                        "text": " ".join(chunk_words),
                        "file_name": pdf_path.name,
                        "document_id": document_id,
                        "page_number": page_number,
                        "chunk_index": document_chunk_index,
                    })

                    document_chunk_index += 1

                    if chunk_start + CHUNK_SIZE >= len(words):
                        break

        print(
            f"Extracted {document_chunk_index} chunks "
            f"from {pdf_path.name}"
        )

    if not records:
        raise RuntimeError(
            "No extractable PDF text found. Scanned PDFs may need OCR."
        )

    return records


def is_rate_limit_error(error):
    return (
        getattr(error, "code", None) == 429
        or "429" in str(error)
        or "RESOURCE_EXHAUSTED" in str(error)
    )


def wait_for_token_budget(token_count, history):
    if token_count > TOKEN_LIMIT_PER_MINUTE:
        raise RuntimeError(
            f"Batch has {token_count} tokens; reduce batch size."
        )

    while True:
        now = time.monotonic()

        while history and now - history[0][0] >= TOKEN_WINDOW_SECONDS:
            history.popleft()

        used = sum(tokens for _, tokens in history)

        if used + token_count <= TOKEN_LIMIT_PER_MINUTE:
            history.append((now, token_count))
            return

        wait_seconds = (
            TOKEN_WINDOW_SECONDS - (now - history[0][0]) + 1
        )

        print(f"Token limit reached. Waiting {wait_seconds:.1f}s...")
        time.sleep(max(wait_seconds, 1))


def generate_embeddings(client, records):
    vectors = []
    history = deque()

    for start in range(0, len(records), BATCH_SIZE):
        batch = records[start:start + BATCH_SIZE]
        texts = [record["text"] for record in batch]

        token_result = client.models.count_tokens(
            model=EMBEDDING_MODEL,
            contents=texts,
        )

        token_count = token_result.total_tokens
        wait_for_token_budget(token_count, history)

        for attempt in range(8):
            try:
                response = client.models.embed_content(
                    model=EMBEDDING_MODEL,
                    contents=texts,
                    config=types.EmbedContentConfig(
                        task_type="RETRIEVAL_DOCUMENT",
                        output_dimensionality=EMBEDDING_DIMENSION,
                    ),
                )

                batch_vectors = [
                    item.values for item in response.embeddings
                ]

                if len(batch_vectors) != len(batch):
                    raise RuntimeError("Embedding count mismatch.")

                if any(
                    len(vector) != EMBEDDING_DIMENSION
                    for vector in batch_vectors
                ):
                    raise RuntimeError("Embedding dimension mismatch.")

                vectors.extend(batch_vectors)
                break

            except Exception as error:
                if not is_rate_limit_error(error) or attempt == 7:
                    raise

                delay = min(10 * (2 ** attempt), 120)
                print(f"Gemini rate limit. Retrying in {delay}s...")
                time.sleep(delay)

        print(
            f"Embedded {len(vectors)}/{len(records)} chunks"
        )

    return vectors


def create_test_collection():
    if utility.has_collection(COLLECTION_NAME):
        raise RuntimeError(
            f"{COLLECTION_NAME} already exists. "
            "Refusing to overwrite it."
        )

    fields = [
        FieldSchema(
            name="id",
            dtype=DataType.INT64,
            is_primary=True,
            auto_id=True,
        ),
        FieldSchema(
            name="text",
            dtype=DataType.VARCHAR,
            max_length=65535,
        ),
        FieldSchema(
            name="embedding",
            dtype=DataType.FLOAT_VECTOR,
            dim=EMBEDDING_DIMENSION,
        ),
        FieldSchema(
            name="file_name",
            dtype=DataType.VARCHAR,
            max_length=512,
        ),
        FieldSchema(
            name="document_id",
            dtype=DataType.VARCHAR,
            max_length=64,
        ),
        FieldSchema(
            name="page_number",
            dtype=DataType.INT64,
        ),
        FieldSchema(
            name="chunk_index",
            dtype=DataType.INT64,
        ),
    ]

    schema = CollectionSchema(
        fields,
        description="GutBot research PDF test knowledge base",
    )

    collection = Collection(
        COLLECTION_NAME,
        schema,
        using="default",
    )

    collection.create_index(
        "embedding",
        {
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {"nlist": 16},
        },
    )

    return collection


def main():
    if not settings.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    print("Extracting PDF text...")
    records = extract_pdf_chunks()
    print(f"Extracted {len(records)} chunks.")

    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    print("\nConnecting to Milvus...")
    connections.connect(
        alias="default",
        host=settings.MILVUS_HOST,
        port=settings.MILVUS_PORT,
    )

    if utility.has_collection(COLLECTION_NAME):
        raise RuntimeError(
            f"{COLLECTION_NAME} already exists. Stopping safely."
        )

    print("\nGenerating document embeddings...")
    vectors = generate_embeddings(client, records)

    if len(vectors) != len(records):
        raise RuntimeError("Final embedding count mismatch.")

    print("\nCreating separate test collection...")
    collection = create_test_collection()

    insert_data = [
        {
            **record,
            "embedding": vector,
        }
        for record, vector in zip(records, vectors)
    ]

    batch_size = 50

    for start in range(0, len(insert_data), batch_size):
        batch = insert_data[start:start + batch_size]
        collection.insert(batch)
        collection.flush()
        print(
            f"Inserted {min(start + len(batch), len(insert_data))}"
            f"/{len(insert_data)} chunks"
        )

    if collection.num_entities != len(records):
        raise RuntimeError("Milvus record count mismatch.")

    collection.load()

    print("\nINGESTION COMPLETED")
    print("Collection:", COLLECTION_NAME)
    print("PDF chunks inserted:", collection.num_entities)


if __name__ == "__main__":
    main()
