"""
Agent 1 — SoWParserAgent
Extracts structured data from Statement of Work text using AutoGen + Claude Haiku.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.anthropic import AnthropicChatCompletionClient
from pathlib import Path
from dotenv import load_dotenv

from models.schemas import ExtractedSoWData

# Load .env from this file's directory upward (capstone-projects/.env wins if local is placeholder)
for _p in reversed([Path(__file__).parents[i] for i in range(4)]):
    if (_p / ".env").exists():
        load_dotenv(_p / ".env", override=False)

_SYSTEM_PROMPT = (
    "You are an expert project analyst specialising in extracting structured data "
    "from Statements of Work. When given a SoW text, call the extract_sow_fields "
    "tool with the full text. After the tool returns, reply with TERMINATE."
)


def _create_client() -> AnthropicChatCompletionClient:
    return AnthropicChatCompletionClient(
        model="claude-sonnet-4-6",
        api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        temperature=0.1,
    )


def _parse_budget(text: str) -> float | None:
    match = re.search(r"[\£\$\€]?\s*([\d,]+(?:\.\d+)?)\s*(?:GBP|USD|EUR)?", text)
    if match:
        try:
            return float(match.group(1).replace(",", ""))
        except ValueError:
            return None
    return None


def _extract_section(text: str, header: str, next_headers: list[str]) -> str:
    pattern = rf"{re.escape(header)}(.*?)(?={'|'.join(re.escape(h) for h in next_headers)}|$)"
    match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else ""


def _extract_bullets(block: str) -> list[str]:
    items = []
    for line in block.splitlines():
        line = re.sub(r"^[\s\-\*\•]+", "", line).strip()
        # Strip trailing section-number artifacts like "4." or "\n5."
        line = re.sub(r"\n?\d+\.\s*$", "", line).strip()
        # Skip lines that are only a number+dot (section separator noise)
        if line and not re.fullmatch(r"\d+\.", line):
            items.append(line)
    return items


def _do_extract(text: str) -> dict[str, Any]:
    """Programmatically extract all SoW fields from plain text."""
    result: dict[str, Any] = {}

    m = re.search(r"Client[:\s]+([^\n]+)", text, re.IGNORECASE)
    result["client_name"] = m.group(1).strip() if m else None

    m = re.search(r"Project Title[:\s]+([^\n]+)", text, re.IGNORECASE)
    result["project_title"] = m.group(1).strip() if m else None

    m = re.search(r"Start Date[:\s]+([^\n]+)", text, re.IGNORECASE)
    result["start_date"] = m.group(1).strip() if m else None

    m = re.search(r"End Date[:\s]+([^\n]+)", text, re.IGNORECASE)
    result["end_date"] = m.group(1).strip() if m else None

    m = re.search(r"Budget[:\s]+([^\n]+)", text, re.IGNORECASE)
    if m:
        budget_str = m.group(1).strip()
        result["budget"] = _parse_budget(budget_str)
        currency_m = re.search(r"\b(GBP|USD|EUR)\b", budget_str, re.IGNORECASE)
        result["currency"] = currency_m.group(1).upper() if currency_m else "GBP"
    else:
        result["budget"] = None
        result["currency"] = None

    if not result.get("currency"):
        m = re.search(r"Currency[:\s]+([^\n]+)", text, re.IGNORECASE)
        result["currency"] = m.group(1).strip() if m else None

    m = re.search(r"Team Size[:\s]+(\d+)", text, re.IGNORECASE)
    result["team_size"] = int(m.group(1)) if m else None

    block = _extract_section(text, "PAYMENT TERMS", ["DELIVERABLES", "TECHNOLOGIES", "ASSUMPTIONS"])
    result["payment_terms"] = block.replace("\n", " ").strip() or None

    block = _extract_section(text, "DELIVERABLES", ["TECHNOLOGIES", "ASSUMPTIONS", "OUT OF SCOPE"])
    result["deliverables"] = _extract_bullets(block) if block else []

    block = _extract_section(text, "TECHNOLOGIES", ["ASSUMPTIONS", "OUT OF SCOPE", "AUTHORISATION"])
    if block:
        techs = []
        for t in re.split(r"[,;\n]", block):
            t = re.sub(r"\s*\d+\.\s*$", "", t).strip()
            if t and not re.fullmatch(r"\d+\.", t):
                techs.append(t)
        result["technologies"] = techs
    else:
        result["technologies"] = []

    block = _extract_section(text, "ASSUMPTIONS", ["OUT OF SCOPE", "AUTHORISATION"])
    result["assumptions"] = _extract_bullets(block) if block else []

    block = _extract_section(text, "OUT OF SCOPE", ["AUTHORISATION", "SIGNATURES"])
    result["out_of_scope"] = _extract_bullets(block) if block else []

    return result


class SoWParserAgent:
    """AutoGen AssistantAgent that extracts SoW fields from PDF text."""

    def __init__(self) -> None:
        self._last_result: dict | None = None

    async def _run_async(self, pdf_text: str) -> ExtractedSoWData:
        self._last_result = None
        agent_self = self

        def extract_sow_fields(text: str) -> str:
            """Extract structured fields (client, dates, budget, deliverables, tech, etc.) from Statement of Work text."""
            extracted = _do_extract(text)
            agent_self._last_result = extracted
            return json.dumps(extracted, indent=2)

        agent = AssistantAgent(
            name="SoWParser",
            model_client=_create_client(),
            tools=[extract_sow_fields],
            system_message=_SYSTEM_PROMPT,
        )

        await agent.run(
            task=(
                "Call the extract_sow_fields tool with this full Statement of Work text:\n\n"
                f"{pdf_text}"
            )
        )
        await agent.close()

        if self._last_result:
            try:
                return ExtractedSoWData(**self._last_result)
            except Exception:
                pass

        # Fallback: extract directly
        raw = _do_extract(pdf_text)
        try:
            return ExtractedSoWData(**raw)
        except Exception:
            return ExtractedSoWData()

    def parse(self, pdf_text: str) -> ExtractedSoWData:
        """Synchronous wrapper — runs the async AutoGen agent."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Streamlit / Jupyter context — use a new loop in a thread
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, self._run_async(pdf_text))
                    return future.result()
            else:
                return loop.run_until_complete(self._run_async(pdf_text))
        except RuntimeError:
            return asyncio.run(self._run_async(pdf_text))
