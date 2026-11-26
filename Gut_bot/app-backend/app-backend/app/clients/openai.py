import traceback
import time
import time
from google import genai
from google.genai import types

from app.config.config import settings


# Gemini client for chatbot answer generation.
gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)


def chatgpt(messages, model="gpt-4o-mini"):
    """
    Generate a chatbot response using Google Gemini.

    The function name and return structure are retained
    for compatibility with the existing conversation service.
    """
    try:
        system_messages = []
        conversation_history = []

        for message in messages:
            role = message.get("role")
            content = message.get("content", "")

            if role == "system":
                system_messages.append(str(content))
            elif role == "user":
                conversation_history.append({
                    "role": "user",
                    "parts": [{"text": str(content)}]
                })
            elif role == "assistant":
                conversation_history.append({
                    "role": "model",
                    "parts": [{"text": str(content)}]
                })

        if not conversation_history:
            raise ValueError("No user message found.")

        latest_message = conversation_history.pop()

        if latest_message["role"] != "user":
            raise ValueError("The latest message must be from the user.")

        completion = None

        for attempt in range(3):
            try:
                completion = gemini_client.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=conversation_history + [latest_message],
                    config={
                        "system_instruction": "\\n\\n".join(system_messages)
                    } if system_messages else None
                )
                break

            except Exception as error:
                error_code = getattr(error, "code", None)

                if error_code != 503 or attempt == 2:
                    raise

                wait_seconds = 2 ** (attempt + 1)
                print(
                    f"Gemini temporarily unavailable. "
                    f"Retrying in {wait_seconds} seconds..."
                )
                time.sleep(wait_seconds)

        response = completion.text

        if not response:
            raise RuntimeError("Gemini returned an empty response.")

        usage = completion.usage_metadata

        metadata = {
            "id": getattr(completion, "response_id", None),
            "model": settings.GEMINI_MODEL,
            "provider": "google_gemini",
            "prompt_tokens": (
                usage.prompt_token_count if usage else None
            ),
            "completion_tokens": (
                usage.candidates_token_count if usage else None
            ),
            "total_tokens": (
                usage.total_token_count if usage else None
            ),
            "object": "gemini.generate_content",
            "choices": 1
        }

        return response, metadata

    except Exception as error:
        traceback.print_exc()
        raise RuntimeError(
            f"Gemini chat completion failed: {error}"
        ) from error



def get_embedding(text, model="gemini-embedding-001"):
    """
    Generate Gemini query embeddings for Milvus retrieval.
    Uses the same model and dimensions as the migrated documents.
    """
    try:
        if isinstance(text, str):
            text = [text]

        if not isinstance(text, list) or not text:
            raise ValueError("Input must be a non-empty string or list.")

        texts = [
            item.replace("\\n", " ")
            for item in text
        ]

        response = gemini_client.models.embed_content(
            model="gemini-embedding-001",
            contents=texts,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=1536,
            ),
        )

        vectors = [
            embedding.values
            for embedding in response.embeddings
        ]

        if len(vectors) != len(texts):
            raise RuntimeError("Unexpected number of Gemini embeddings.")

        if any(len(vector) != 1536 for vector in vectors):
            raise RuntimeError("Unexpected Gemini embedding dimension.")

        return vectors

    except Exception as error:
        traceback.print_exc()
        raise RuntimeError(
            f"Gemini query embedding failed: {error}"
        ) from error
