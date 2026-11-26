import json
import time
from pathlib import Path
from collections import deque

from google import genai
from google.genai import types
from pymilvus import (
    connections,
    FieldSchema,
    CollectionSchema,
    DataType,
    Collection,
    utility,
)
from google.genai.errors import ClientError

from app.config.config import settings


# Configuration
SOURCE_FILE = Path("../../milvus_chunks.json")
OLD_COLLECTION = "text_embeddings_4"
NEW_COLLECTION = "text_embeddings_gemini_001"

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSION = 1536

BATCH_SIZE = 2
TOKEN_LIMIT_PER_MINUTE = 24000
TOKEN_WINDOW_SECONDS = 60
MAX_RETRIES = 8


def is_rate_limit_error(error):
    return (
        getattr(error, "code", None) == 429
        or "429" in str(error)
        or "RESOURCE_EXHAUSTED" in str(error)
    )


def wait_for_token_budget(batch_tokens, usage_history):
    while True:
        now = time.monotonic()

        while usage_history and now - usage_history[0][0] >= TOKEN_WINDOW_SECONDS:
            usage_history.popleft()

        used_tokens = sum(tokens for _, tokens in usage_history)

        if used_tokens + batch_tokens <= TOKEN_LIMIT_PER_MINUTE:
            usage_history.append((now, batch_tokens))
            return

        wait_seconds = TOKEN_WINDOW_SECONDS - (now - usage_history[0][0]) + 1
        print(f"Token budget reached. Waiting {wait_seconds:.1f} seconds...")
        time.sleep(max(wait_seconds, 1))


# Validate source
if not SOURCE_FILE.exists():
    raise FileNotFoundError(f"Source file not found: {SOURCE_FILE}")

if not settings.GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not configured.")

with SOURCE_FILE.open() as file:
    records = json.load(file)

if len(records) != 287:
    raise RuntimeError(f"Expected 287 records, found {len(records)}.")

required_fields = ["text", "file", "chunk", "directory"]

for index, record in enumerate(records):
    if any(record.get(field) is None for field in required_fields):
        raise ValueError(f"Record {index} is missing required metadata.")

    if not isinstance(record["text"], str) or not record["text"].strip():
        raise ValueError(f"Record {index} has invalid text.")


# Connect to Gemini and Milvus
client = genai.Client(api_key=settings.GEMINI_API_KEY)

connections.connect(
    alias="default",
    host=settings.MILVUS_HOST,
    port=settings.MILVUS_PORT,
)

if not utility.has_collection(OLD_COLLECTION):
    raise RuntimeError("Original collection is missing.")

if utility.has_collection(NEW_COLLECTION):
    raise RuntimeError(
        f"Destination '{NEW_COLLECTION}' already exists. "
        "Refusing to overwrite it."
    )

original = Collection(OLD_COLLECTION)

if original.num_entities != 287:
    raise RuntimeError(
        f"Original collection has {original.num_entities} records, not 287."
    )

print("Source records validated:", len(records))
print("Original collection verified:", original.num_entities)
print("Destination collection is available.")


# Count tokens for every batch before embedding.
print("\nCounting tokens for embedding batches...")

batches = []

for start in range(0, len(records), BATCH_SIZE):
    batch = records[start:start + BATCH_SIZE]
    texts = [record["text"] for record in batch]

    count_result = client.models.count_tokens(
        model=EMBEDDING_MODEL,
        contents=texts,
    )

    token_count = count_result.total_tokens

    if token_count > TOKEN_LIMIT_PER_MINUTE:
        raise RuntimeError(
            f"Batch starting at record {start} has {token_count} tokens, "
            "exceeding the configured token budget."
        )

    batches.append((start, batch, texts, token_count))

print("Batches prepared:", len(batches))


# Generate embeddings with rolling token budget.
all_vectors = []
usage_history = deque()

for start, batch, texts, token_count in batches:

    wait_for_token_budget(token_count, usage_history)

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.embed_content(
                model=EMBEDDING_MODEL,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type="RETRIEVAL_DOCUMENT",
                    output_dimensionality=EMBEDDING_DIMENSION,
                ),
            )

            vectors = [
                embedding.values
                for embedding in response.embeddings
            ]

            if len(vectors) != len(batch):
                raise RuntimeError("Unexpected number of returned vectors.")

            if any(
                len(vector) != EMBEDDING_DIMENSION
                for vector in vectors
            ):
                raise RuntimeError("Unexpected embedding dimension.")

            all_vectors.extend(vectors)
            break

        except Exception as error:
            if not is_rate_limit_error(error) or attempt == MAX_RETRIES - 1:
                raise

            delay = min(10 * (2 ** attempt), 120)
            print(
                f"Rate limit hit at record {start}. "
                f"Retry {attempt + 1}/{MAX_RETRIES} in {delay} seconds."
            )
            time.sleep(delay)

    completed = min(start + len(batch), len(records))
    print(
        f"Embedded {completed}/{len(records)} records "
        f"({token_count} tokens in this batch)"
    )


if len(all_vectors) != len(records):
    raise RuntimeError("Embedding count mismatch. Stopping.")


print("\nAll Gemini embeddings generated successfully.")


# Final safety checks before collection creation.
if utility.has_collection(NEW_COLLECTION):
    raise RuntimeError(
        "Destination collection appeared during migration. "
        "Refusing to modify it."
    )

if original.num_entities != 287:
    raise RuntimeError("Original collection changed unexpectedly.")


# Create a separate Gemini collection.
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
]

schema = CollectionSchema(
    fields,
    description="Gemini 001 document embeddings",
    enable_dynamic_field=True,
)

collection = Collection(
    NEW_COLLECTION,
    schema,
    using="default",
)

index_params = {
    "metric_type": "COSINE",
    "index_type": "IVF_FLAT",
    "params": {"nlist": 128},
}

collection.create_index("embedding", index_params)


# Insert text, vectors and original metadata.
insert_data = [
    {
        "text": record["text"],
        "embedding": vector,
        "file": record["file"],
        "chunk": record["chunk"],
        "directory": record["directory"],
    }
    for record, vector in zip(records, all_vectors)
]

collection.insert(insert_data)
collection.flush()

actual_count = collection.num_entities

if actual_count != len(records):
    raise RuntimeError(
        f"Expected {len(records)} records, found {actual_count}."
    )

collection.load()

print("\nMIGRATION COMPLETED")
print("New collection:", NEW_COLLECTION)
print("Inserted records:", actual_count)
print("Embedding model:", EMBEDDING_MODEL)
print("Embedding dimension:", EMBEDDING_DIMENSION)
print("Original collection remains unchanged:", original.num_entities)
