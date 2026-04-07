"""
Router Agent — AutoGen 0.4+ query classifier.

Uses an AutoGen AssistantAgent with a registered tool to classify
incoming queries into: v_process | agile | both
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import os
from typing import Callable, Awaitable

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_core import CancellationToken
from autogen_core.models import ModelInfo
from autogen_ext.models.anthropic import AnthropicChatCompletionClient
from dotenv import load_dotenv

load_dotenv()

SYSTEM_MESSAGE = """You are an expert query router for a knowledge base with two document sets:

1. V-Process (V-Model): Verification & Validation model, SDLC phases, plan-driven development,
   requirements analysis, system design, architecture design, module design, coding,
   unit testing, integration testing, system testing, acceptance testing,
   traceability matrix, entry/exit criteria.

2. Agile: Agile manifesto, Scrum framework, sprints, ceremonies (sprint planning,
   daily standup, sprint review, retrospective), artifacts (product backlog, sprint backlog,
   increment, burndown chart), roles (Product Owner, Scrum Master, Developers),
   user stories, story points, velocity.

You MUST call the route_query tool for every query. Never respond in plain text only."""


def _run_async(coro):
    """Run an async coroutine safely, even from within an existing event loop (e.g. Streamlit)."""
    try:
        loop = asyncio.get_running_loop()
        # Already inside a running loop — offload to a separate thread
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()
    except RuntimeError:
        return asyncio.run(coro)


class RouterAgent:
    """AutoGen-powered query router using tool_use classification."""

    def __init__(self) -> None:
        self._result: dict = {}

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

        result_store = self._result  # mutable reference captured by closure

        def route_query(target: str, reasoning: str) -> str:
            """
            Route the query to the correct knowledge base.
            target: 'v_process' for V-Model questions, 'agile' for Agile/Scrum questions,
                    'both' for comparisons or questions spanning both methodologies.
            reasoning: Brief explanation of the routing decision.
            """
            result_store.clear()
            result_store["target"] = target
            result_store["reasoning"] = reasoning
            return f"Routed to: {target}"

        self.agent = AssistantAgent(
            name="RouterAssistant",
            model_client=model_client,
            tools=[route_query],
            system_message=SYSTEM_MESSAGE,
            reflect_on_tool_use=False,
            max_tool_iterations=1,
        )

    async def _route_async(self, query: str) -> dict:
        self._result.clear()
        await self.agent.on_messages(
            [TextMessage(content=query, source="user")],
            CancellationToken(),
        )
        return {
            "query": query,
            "target": self._result.get("target", "both"),
            "reasoning": self._result.get("reasoning", "Fallback: routed to both indexes."),
        }

    def route(self, query: str) -> dict:
        """
        Returns:
            {"query": str, "target": "v_process"|"agile"|"both", "reasoning": str}
        """
        return _run_async(self._route_async(query))


if __name__ == "__main__":
    agent = RouterAgent()
    test_queries = [
        "What are the exit criteria for the requirements analysis phase?",
        "How does sprint planning work in Scrum?",
        "How does V-Model compare to Agile in handling requirement changes?",
    ]
    for q in test_queries:
        result = agent.route(q)
        print(f"Query  : {q}")
        print(f"Target : {result['target']}")
        print(f"Reason : {result['reasoning']}")
        print()
