import logging
from typing import AsyncGenerator

from langchain_anthropic import ChatAnthropic
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough

from src.config import settings
from src.vectorstore.qdrant_store import get_vector_store

logger = logging.getLogger(__name__)

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a knowledgeable assistant. Answer the user's question using ONLY the provided context.
If the context does not contain enough information to answer the question, say so clearly.
Always cite the source document(s) you used in your answer.

Context:
{context}"""),
    ("human", "{question}"),
])


def format_docs(docs: list[Document]) -> str:
    parts = []
    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get("source", "unknown")
        parts.append(f"[{i}] Source: {source}\n{doc.page_content}")
    return "\n\n---\n\n".join(parts)


def build_llm() -> ChatAnthropic:
    return ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
        max_tokens=2048,
    )


def build_rag_chain():
    vector_store = get_vector_store()
    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": settings.top_k},
    )
    llm = build_llm()

    chain = (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | RAG_PROMPT
        | llm
        | StrOutputParser()
    )
    return chain


def query(question: str) -> dict:
    vector_store = get_vector_store()
    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": settings.top_k},
    )

    retrieved_docs = retriever.invoke(question)
    context = format_docs(retrieved_docs)

    llm = build_llm()
    chain = RAG_PROMPT | llm | StrOutputParser()
    answer = chain.invoke({"context": context, "question": question})

    return {
        "answer": answer,
        "sources": [
            {
                "source": doc.metadata.get("source", "unknown"),
                "file_type": doc.metadata.get("file_type", "unknown"),
                "snippet": doc.page_content[:300],
            }
            for doc in retrieved_docs
        ],
    }


async def query_stream(question: str) -> AsyncGenerator[str, None]:
    vector_store = get_vector_store()
    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": settings.top_k},
    )

    retrieved_docs = retriever.invoke(question)
    context = format_docs(retrieved_docs)

    llm = build_llm()
    chain = RAG_PROMPT | llm | StrOutputParser()

    async for chunk in chain.astream({"context": context, "question": question}):
        yield chunk
