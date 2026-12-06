from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_ollama import OllamaEmbeddings

from core.config import settings
from rag.pipeline import RAGPipeline
from rag.retriever import ParentChunkRetriever

_embeddings = OllamaEmbeddings(model="qwen3-embedding:0.6b", dimensions=1024)

_vector_store = Milvus(
    embedding_function=_embeddings,
    collection_name="insurance_collection",
    builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
    vector_field=["dense", "sparse"],
    connection_args={"uri": settings.milvus_url},
    auto_id=True,
)

pipeline = RAGPipeline(_vector_store)
retriever = ParentChunkRetriever(_vector_store)


def close_rag() -> None:
    pipeline.close()
    _vector_store.client.close()


__all__ = ["pipeline", "retriever", "close_rag"]
