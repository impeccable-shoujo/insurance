from functools import cache

from core.config import settings


@cache
def get_vector_store():
    from langchain_milvus import BM25BuiltInFunction, Milvus
    from langchain_ollama import OllamaEmbeddings

    embeddings = OllamaEmbeddings(model="qwen3-embedding:0.6b", dimensions=1024)
    return Milvus(
        embedding_function=embeddings,
        collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.milvus_url},
        auto_id=True,
    )


@cache
def get_pipeline():
    from rag.pipeline import RAGPipeline

    return RAGPipeline(get_vector_store())


@cache
def get_retriever():
    from rag.retriever import ParentChunkRetriever

    return ParentChunkRetriever(get_vector_store())


def close_rag() -> None:
    if get_pipeline.cache_info().currsize:
        get_pipeline().close()
    if get_vector_store.cache_info().currsize:
        get_vector_store().client.close()


__all__ = ["get_vector_store", "get_pipeline", "get_retriever", "close_rag"]
