import re
from collections import defaultdict

from pymilvus import connections, Collection, utility
from app.config.config import settings

MILVUS_COLLECTION_NAME = settings.MILVUS_COLLECTION_NAME
MILVUS_HOST = settings.MILVUS_HOST
MILVUS_PORT = settings.MILVUS_PORT

# Connect to Milvus
try:
    connections.connect(alias="default", host=MILVUS_HOST, port=MILVUS_PORT)
    print("Connected to Milvus successfully.")
except Exception as e:
    raise ConnectionError(f"Failed to connect to Milvus: {e}")


# Search in Milvus

def get_context(vectors, top_k=5, include_metadata=True):
    if not utility.has_collection(MILVUS_COLLECTION_NAME):
        raise ValueError(
            f"Collection '{MILVUS_COLLECTION_NAME}' does not exist in Milvus."
        )

    if not isinstance(vectors, list) or not vectors:
        raise ValueError("Invalid input: 'vectors' must be a non-empty list.")

    collection = Collection(MILVUS_COLLECTION_NAME, using="default")
    collection.load()

    search_params = {
        "metric_type": "COSINE",
        "params": {"nprobe": 10}
    }

    try:
        results = collection.search(
            data=[vectors[0]],
            anns_field="embedding",
            param=search_params,
            limit=top_k,
            output_fields=["text"]
        )

        if not results or not results[0]:
            return [], "No relevant context found."

        contexts = []
        context_vectors = []

        for hit in results[0]:
            text = hit.entity.get("text") or ""
            contexts.append(text)

            if include_metadata:
                context_vectors.append({
                    "id": hit.id,
                    "similarity": float(hit.score),
                    "metadata": {
                        "text": text
                    }
                })

        augmented_query = "\n\n---\n\n".join(contexts)
        augmented_query += "\n\n-----\n\n"

        return context_vectors, augmented_query

    except Exception as e:
        raise RuntimeError(f"Error during search: {e}")



def _is_reference_chunk(text):
    """
    Identify chunks predominantly containing bibliography entries.
    This is a ranking signal, not a hard exclusion.
    """
    text_lower = text.lower()

    reference_headings = [
        "references",
        "bibliography",
        "literature cited",
        "reference list"
    ]

    if any(
        re.search(
            rf"(?im)^\s*#*\s*{re.escape(heading)}\s*$",
            text_lower
        )
        for heading in reference_headings
    ):
        return True

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    if len(lines) < 3:
        return False

    citation_lines = sum(
        bool(re.match(r"^[-•]?\s*\d{1,3}[.)]?\s+['\"]?[A-Z]", line))
        for line in lines
    )

    return citation_lines / len(lines) >= 0.5


def get_hybrid_context(vectors, question, top_k=5):
    """
    Hybrid retrieval using semantic search, keyword matching,
    Reciprocal Rank Fusion, and adjacent chunk expansion.
    """

    if not utility.has_collection(MILVUS_COLLECTION_NAME):
        raise ValueError(
            f"Collection '{MILVUS_COLLECTION_NAME}' does not exist."
        )

    if not isinstance(vectors, list) or not vectors:
        raise ValueError("Vectors must be a non-empty list.")

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must be a non-empty string.")

    collection = Collection(MILVUS_COLLECTION_NAME, using="default")
    collection.load()

    try:
        # 1. Semantic retrieval
        semantic_results = collection.search(
            data=[vectors[0]],
            anns_field="embedding",
            param={
                "metric_type": "COSINE",
                "params": {"nprobe": 10}
            },
            limit=20,
            output_fields=["text", "file", "chunk", "directory"]
        )

        # 2. Retrieve all existing chunks for keyword matching
        rows = collection.query(
            expr="id >= 0",
            output_fields=[
                "id", "text", "file", "chunk", "directory"
            ],
            limit=1000
        )

        documents = {
            row["id"]: {
                "id": row["id"],
                "text": row.get("text") or "",
                "file": row.get("file") or "",
                "chunk": row.get("chunk"),
                "directory": row.get("directory") or "",
                "similarity": 0.0
            }
            for row in rows
        }

        # 3. Build semantic ranking
        semantic_rank = {}

        for rank, hit in enumerate(semantic_results[0], start=1):
            doc_id = hit.id

            if doc_id in documents:
                documents[doc_id]["similarity"] = float(hit.score)
                semantic_rank[doc_id] = rank

        # 4. Keyword matching
        stopwords = {
            "what", "are", "is", "the", "a", "an", "and",
            "or", "of", "in", "on", "to", "for", "how",
            "does", "do", "explain", "describe", "with",
            "from", "by", "about", "it", "its"
        }

        terms = {
            term.lower()
            for term in re.findall(r"[a-zA-Z0-9]+", question)
            if len(term) > 2 and term.lower() not in stopwords
        }

        keyword_scores = {}

        for doc_id, document in documents.items():
            text = document["text"].lower()

            score = sum(
                len(re.findall(
                    rf"\b{re.escape(term)}\b",
                    text
                ))
                for term in terms
            )

            if score > 0:
                keyword_scores[doc_id] = score

        keyword_rank = {
            doc_id: rank
            for rank, (doc_id, _) in enumerate(
                sorted(
                    keyword_scores.items(),
                    key=lambda item: item[1],
                    reverse=True
                ),
                start=1
            )
        }

        # 5. Reciprocal Rank Fusion
        rrf_scores = defaultdict(float)
        rrf_constant = 60

        for doc_id, rank in semantic_rank.items():
            rrf_scores[doc_id] += 1 / (rrf_constant + rank)

        for doc_id, rank in keyword_rank.items():
            rrf_scores[doc_id] += 1 / (rrf_constant + rank)

        # 6. Expand adjacent chunks from the same source PDF
        ranked_ids = sorted(
            rrf_scores,
            key=rrf_scores.get,
            reverse=True
        )

        expanded_ids = set(ranked_ids)

        selected_for_expansion = ranked_ids[:top_k]

        for doc_id in selected_for_expansion:
            document = documents[doc_id]
            file_name = document["file"]
            chunk_number = document["chunk"]

            if not file_name or chunk_number is None:
                continue

            for neighbor_id, neighbor in documents.items():
                if (
                    neighbor["file"] == file_name
                    and neighbor["chunk"] is not None
                    and abs(neighbor["chunk"] - chunk_number) == 1
                ):
                    expanded_ids.add(neighbor_id)

        # 7. Final ranking - exclude bibliography chunks
        filtered_ids = [
            doc_id
            for doc_id in expanded_ids
            if not _is_reference_chunk(documents[doc_id]["text"])
        ]

        final_ids = sorted(
            filtered_ids,
            key=lambda doc_id: (
                rrf_scores.get(doc_id, 0),
                documents[doc_id]["similarity"]
            ),
            reverse=True
        )[:top_k]

        context_vectors = []
        contexts = []

        for doc_id in final_ids:
            document = documents[doc_id]

            context_vectors.append({
                "id": doc_id,
                "similarity": document["similarity"],
                "metadata": {
                    "text": document["text"],
                    "file": document["file"],
                    "chunk": document["chunk"],
                    "directory": document["directory"],
                    "rrf_score": rrf_scores.get(doc_id, 0)
                }
            })

            contexts.append(
                f"[Source: {document['file']} | "
                f"Chunk: {document['chunk']}]\n"
                f"{document['text']}"
            )

        if not contexts:
            return [], "No relevant context found."

        augmented_query = "\n\n---\n\n".join(contexts)
        augmented_query += "\n\n-----\n\n"

        return context_vectors, augmented_query

    except Exception as error:
        raise RuntimeError(
            f"Error during hybrid retrieval: {error}"
        ) from error


def get_research_context(vectors, top_k=5):
    """
    Retrieve research PDF passages from the dedicated research collection.
    Does not modify or access the production collection.
    """
    collection_name = settings.GUTBOT_RESEARCH_COLLECTION_NAME

    if not utility.has_collection(collection_name):
        raise ValueError(
            f"Research collection '{collection_name}' does not exist."
        )

    if not isinstance(vectors, list) or not vectors:
        raise ValueError("Vectors must be a non-empty list.")

    collection = Collection(collection_name, using="default")
    collection.load()

    try:
        results = collection.search(
            data=[vectors[0]],
            anns_field="embedding",
            param={
                "metric_type": "COSINE",
                "params": {"nprobe": 10}
            },
            limit=top_k,
            output_fields=[
                "text",
                "file_name",
                "page_number",
                "document_id",
                "chunk_index"
            ]
        )

        if not results or not results[0]:
            return [], "No relevant research passages found."

        context_vectors = []
        passages = []

        for index, hit in enumerate(results[0], start=1):
            raw_file_name = hit.entity.get("file_name") or "Unknown source"

            display_names = {
                "89196.pdf": "Update on the Gut Microbiome in Health and Diseases.pdf",
                "microorganisms-12-02333.pdf": "Unraveling the Role of the Human Gut Microbiome in Health and Diseases.pdf",
                "cimb-47-00106.pdf": "Advancements in the Pathogenesis, Diagnosis, and Therapeutic Implications of Intestinal Bacteria.pdf",
                "MCO2-5-e70012.pdf": "Gut microbiota in health and disease: advances and future prospects.pdf",
                "S2632289724000069a.pdf": "Establishment and perturbation of human gut microbiome: common trends and variations between Indian and global populations.pdf",
                "jmb-35-e2412001.pdf": "Advancing Gut Microbiome Research: The Shift from Metagenomics to Multi-Omics and Future Perspectives.pdf",
                "fmicb-16-1626002.pdf": "Enhanced metagenomic strategies for elucidating the complexities of gut microbiota: a review.pdf",
                "99913.pdf": "Unlocking the secrets of the human gut microbiota: Comprehensive review on its role in different diseases.pdf",
                "JGH Open - 2023 - Kedia - Human gut microbiome A primer for the clinician.pdf": "Human gut microbiome: A primer for the clinician.pdf",
            }

            raw_file_name = " ".join(raw_file_name.replace("\xa0", " ").split())
            file_name = display_names.get(raw_file_name, raw_file_name)

            page_number = hit.entity.get("page_number")
            content = hit.entity.get("text") or ""

            context_vectors.append({
                "id": hit.id,
                "similarity": float(hit.score),
                "metadata": {
                    "file_name": file_name,
                    "page_number": page_number,
                    "document_id": hit.entity.get("document_id"),
                    "chunk_index": hit.entity.get("chunk_index"),
                    "text": content
                }
            })

            passages.append(
                f"[Source {index}]\n"
                f"File: {file_name}\n"
                f"Page: {page_number}\n"
                f"Content:\n{content}"
            )

        context = "\n\n---\n\n".join(passages)

        return context_vectors, context

    except Exception as error:
        raise RuntimeError(
            f"Error during research retrieval: {error}"
        ) from error
