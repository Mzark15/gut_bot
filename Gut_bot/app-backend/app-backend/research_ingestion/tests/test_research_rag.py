import re

from pymilvus import connections, Collection

from app.config.config import settings
from app.clients.openai import get_embedding, chatgpt


COLLECTION_NAME = "gutbot_research_test_v2"
TOP_K = 5


def answer_research_question(question):
    connections.connect(
        alias="default",
        host=settings.MILVUS_HOST,
        port=settings.MILVUS_PORT,
    )

    collection = Collection(COLLECTION_NAME)
    collection.load()

    query_vector = get_embedding(question)[0]

    results = collection.search(
        data=[query_vector],
        anns_field="embedding",
        param={
            "metric_type": "COSINE",
            "params": {"nprobe": 10},
        },
        limit=TOP_K,
        output_fields=["text", "file_name", "page_number"],
    )

    passages = []
    source_map = {}

    for index, hit in enumerate(results[0], 1):
        file_name = hit.entity.get("file_name")
        page_number = hit.entity.get("page_number")
        content = hit.entity.get("text")

        source_map[index] = {
            "file_name": file_name,
            "page_number": page_number,
        }

        passages.append(
            f"""
[Source {index}]
Content:
{content}
"""
        )

    context = "\n\n".join(passages)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a scientific research assistant. "
                "Answer using only the supplied research passages. "
                "Do not invent facts, findings, or citations. "
                "If the passages do not provide sufficient evidence, "
                "clearly state that. "
                "Cite every supported claim using only the source ID "
                "format [Source 1], [Source 2], etc. "
                "Never write PDF filenames or page numbers yourself. "
                "Only cite source IDs that appear in the supplied context. "
                "If evidence is insufficient, say so rather than guessing. "
                "Distinguish associations from proven causation."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Question:\n{question}\n\n"
                f"Retrieved research passages:\n{context}\n\n"
                "Provide a clear, structured scientific answer. "
                "Use source IDs for citations."
            ),
        },
    ]

    answer, metadata = chatgpt(messages)

    def resolve_citation(match):
        source_id = int(match.group(1))
        source = source_map.get(source_id)

        if source is None:
            return ""

        return (
            f"[{source['file_name']}, "
            f"page {source['page_number']}]"
        )

    def resolve_citations(match):
        source_ids = re.findall(r"\d+", match.group(1))
        citations = []

        for source_id in source_ids:
            source = source_map.get(int(source_id))
            if source:
                citation = (
                    f"[{source['file_name']}, "
                    f"page {source['page_number']}]"
                )
                if citation not in citations:
                    citations.append(citation)

        return ", ".join(citations)

    # Remove any PDF/page citations generated directly by the model.
    answer = re.sub(
        r"\[[^\]]+\.pdf\s*,\s*page\s+\d+\]",
        "",
        answer,
        flags=re.IGNORECASE,
    )

    # Resolve source IDs using the retrieved metadata.
    answer = re.sub(
        r"\[([^\]]*Source[^\]]*)\]",
        resolve_citations,
        answer,
        flags=re.IGNORECASE,
    )

    # Also resolve numeric citations such as [1, 5].
    answer = re.sub(
        r"\[(\s*\d+(?:\s*,\s*\d+)*\s*)\]",
        resolve_citations,
        answer,
    )

    print("\n" + "=" * 80)
    print("QUESTION")
    print(question)

    print("\n" + "=" * 80)
    print("GENERATED ANSWER")
    print(answer)

    print("\n" + "=" * 80)
    print("RETRIEVED SOURCES")

    for index, hit in enumerate(results[0], 1):
        print(
            f"{index}. {hit.entity.get('file_name')} "
            f"| Page {hit.entity.get('page_number')} "
            f"| Score: {hit.score:.4f}"
        )

    print("\n" + "=" * 80)
    print("TOKEN USAGE")
    print(metadata)


if __name__ == "__main__":
    import sys

    question = " ".join(sys.argv[1:]).strip()

    if not question:
        question = (
            "What roles do short-chain fatty acids "
            "play in maintaining gut health?"
        )

    answer_research_question(question)
