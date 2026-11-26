from pinecone import Pinecone
from app.config.config import settings
import time

pc = Pinecone(
        api_key=settings.PINECONE_API_KEY
    )

index_name = settings.PINECONE_INDEX
index = pc.Index(index_name)
time.sleep(1)

def get_context(vectors, top_k=5, include_metadata=True):
    context_vectors = index.query(vector=vectors[0], top_k=top_k, include_metadata=include_metadata)
    contexts = [item['metadata']['text'] for item in context_vectors['matches']]
    augmented_query = "\n\n---\n\n".join(contexts)+"\n\n-----\n\n"
    context_vectors = _remove_values(context_vectors['matches'])
    return context_vectors, augmented_query

def _remove_values(vectors):
    result = []
    for vector in vectors:
        vector_dict = vector.__dict__
        result.append(vector_dict['_data_store'])
    return result
