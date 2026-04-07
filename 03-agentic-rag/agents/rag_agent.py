"""
RAG Agent — AutoGen 0.4+ answer generator.

Retrieves relevant chunks from ChromaDB, builds a context window,
then uses an AutoGen AssistantAgent (Claude Haiku) to generate a grounded answer.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import os

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_core import CancellationToken
from autogen_core.models import ModelInfo
from autogen_ext.models.anthropic import AnthropicChatCompletionClient
from dotenv import load_dotenv

from rag.retriever import Retriever

load_dotenv()

MAX_CONTEXT_CHARS = 6000

SYSTEM_MESSAGE = """You are a knowledgeable assistant specialising in software development
methodologies (V-Model / V-Process and Agile / Scrum).

You answer questions based strictly on the context documents provided in the user message.

Guidelines:
- Answer thoroughly but concisely, drawing only from the provided context.
- If the context is insufficient, state that clearly.
- Do not fabricate information not present in the context.
- Use bullet points or numbered lists where they improve clarity."""


def _run_async(coro):
    """Run an async coroutine safely, even from within an existing event loop (e.g. Streamlit)."""
    try:
        loop = asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()
    except RuntimeError:
        return asyncio.run(coro)


class RAGAgent:
    """AutoGen-powered RAG answer generator."""

    def __init__(self) -> None:
        self.retriever = Retriever()

        model_client = AnthropicChatCompletionClient(
            model="claude-haiku-4-5-20251001",
            api_key=os.environ["ANTHROPIC_API_KEY"],
            model_info=ModelInfo(
                vision=False,
                function_calling=True,
                json_output=False,
                family="claude",
                structured_output=False,
            ),
        )

        # No tools needed — retrieval is done before the conversation
        self.agent = AssistantAgent(
            name="RAGAssistant",
            model_client=model_client,
            system_message=SYSTEM_MESSAGE,
        )

    async def _answer_async(self, query: str, target: str) -> dict:
        # 1. Retrieve relevant chunks
        chunks = self.retriever.retrieve(query, target, n_results=5)

        if not chunks:
            return {
                "answer": (
                    "I couldn't find relevant information in the knowledge base. "
                    "Please rebuild the indexes by running `python rag/indexer.py`."
                ),
                "sources": [],
                "chunks": [],
            }

        # 2. Build context string (cap to avoid token overflow)
        context_parts: list[str] = []
        total_chars = 0
        used_chunks: list[dict] = []
        for i, chunk in enumerate(chunks):
            chunk_text = f"[Document {i + 1}: {chunk['source']}]\n{chunk['document']}"
            if total_chars + len(chunk_text) > MAX_CONTEXT_CHARS:
                break
            context_parts.append(chunk_text)
            used_chunks.append(chunk)
            total_chars += len(chunk_text)

        context = "\n\n---\n\n".join(context_parts)
        user_message = f"Context documents:\n\n{context}\n\n---\n\nQuestion: {query}"

        # 3. Single-turn AutoGen conversation
        await self.agent.on_reset(CancellationToken())
        response = await self.agent.on_messages(
            [TextMessage(content=user_message, source="user")],
            CancellationToken(),
        )

        # 4. Extract text from the response
        answer_text = "No answer generated."
        if response.chat_message:
            content = response.chat_message.content
            if isinstance(content, str):
                answer_text = content.strip()
            elif isinstance(content, list):
                parts = [
                    p.get("text", "") if isinstance(p, dict) else str(p)
                    for p in content
                ]
                answer_text = " ".join(p for p in parts if p).strip()

        # 5. Build deduplicated source list
        sources: list[dict] = []
        seen: set[tuple] = set()
        for chunk in used_chunks:
            meta = chunk.get("metadata", {})
            key = (meta.get("source_file", ""), meta.get("chunk_index", 0))
            if key not in seen:
                sources.append(
                    {
                        "source_file": meta.get("source_file", chunk.get("source", "unknown")),
                        "chunk_index": meta.get("chunk_index", 0),
                        "model_type": meta.get("model_type", "unknown"),
                    }
                )
                seen.add(key)

        return {"answer": answer_text, "sources": sources, "chunks": used_chunks}

    def answer(self, query: str, target: str) -> dict:
        """
        Args:
            query:  The user's question.
            target: "v_process" | "agile" | "both"

        Returns:
            {"answer": str, "sources": list[dict], "chunks": list[dict]}
        """
        return _run_async(self._answer_async(query, target))


if __name__ == "__main__":
    agent = RAGAgent()
    tests = [
        ("What are the exit criteria for the requirements analysis phase?", "v_process"),
        ("How does sprint planning work in Scrum?", "agile"),
        ("How does V-Model compare to Agile in handling requirement changes?", "both"),
    ]
    for query, target in tests:
        print(f"\n{'=' * 60}")
        print(f"Query  : {query}")
        print(f"Target : {target}")
        result = agent.answer(query, target)
        print(f"Answer :\n{result['answer']}")
        print(f"Sources: {[s['source_file'] for s in result['sources']]}")
