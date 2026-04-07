"""
Agent 2 — MasterDataAgent
Enriches extracted SoW data with company master data using AutoGen + Claude Haiku.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
from pathlib import Path
from typing import Any

from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.anthropic import AnthropicChatCompletionClient
from dotenv import load_dotenv

from models.schemas import EnrichedProjectData, ExtractedSoWData

for _p in reversed([Path(__file__).parents[i] for i in range(4)]):
    if (_p / ".env").exists():
        load_dotenv(_p / ".env", override=False)

_SYSTEM_PROMPT = (
    "You are an expert at matching project data against company master data. "
    "Given extracted project data as JSON, call ALL THREE tools in order: "
    "1) lookup_client with the client_name, "
    "2) suggest_framework with project_type and technologies, "
    "3) build_team with project_type and team_size. "
    "After calling all three tools, reply with TERMINATE."
)

_MASTER_DATA_PATH = Path(__file__).parent.parent / "data" / "master_data.json"


def _create_client() -> AnthropicChatCompletionClient:
    return AnthropicChatCompletionClient(
        model="claude-sonnet-4-6",
        api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        temperature=0.1,
    )


def _load_master_data() -> dict:
    with open(_MASTER_DATA_PATH, "r") as f:
        return json.load(f)


def _lookup_client_impl(client_name: str) -> dict | None:
    master = _load_master_data()
    name_lower = client_name.lower()
    for client in master["clients"]:
        if name_lower in client["name"].lower() or client["name"].lower() in name_lower:
            return {
                "client_id": client["id"],
                "account_manager": client["account_manager"],
                "tier": client["tier"],
            }
    return None


def _suggest_framework_impl(project_type: str, technologies: list) -> str:
    master = _load_master_data()
    frameworks = master["delivery_frameworks"]
    pt_lower = (project_type or "").lower()
    if "digital" in pt_lower or "cloud" in pt_lower:
        return "Agile"
    if "infrastructure" in pt_lower:
        return "Hybrid"
    if "data" in pt_lower:
        return "Agile"
    if "cyber" in pt_lower or "security" in pt_lower:
        return "V-Model"
    return frameworks[0]


def _build_team_impl(project_type: str, team_size: int) -> list[dict]:
    master = _load_master_data()
    roles = master["standard_roles"]

    if not team_size or team_size <= 0:
        team_size = 4

    template = [
        ("Project Manager", 1),
        ("Solution Architect", 1),
        ("Senior Developer", 0),
        ("Developer", 0),
        ("Business Analyst", 1),
        ("QA Engineer", 1),
        ("DevOps Engineer", 0),
    ]

    fixed = sum(c for _, c in template)
    remaining = max(0, team_size - fixed)

    composition = []
    for role_name, count in template:
        if role_name == "Senior Developer":
            count = remaining // 2
        elif role_name == "Developer":
            count = remaining - (remaining // 2)

        if count > 0:
            rate = next((r["day_rate"] for r in roles if r["role"] == role_name), 600)
            composition.append({"role": role_name, "count": count, "day_rate": rate})

    # Trim to exact team_size
    total = sum(r["count"] for r in composition)
    if total > team_size:
        for entry in reversed(composition):
            if total <= team_size:
                break
            reduce = min(total - team_size, entry["count"] - 1)
            entry["count"] -= reduce
            total -= reduce
        composition = [r for r in composition if r["count"] > 0]

    return composition


class MasterDataAgent:
    """AutoGen AssistantAgent that enriches project data using master data."""

    def __init__(self) -> None:
        self._enrichment: dict[str, Any] = {}

    async def _run_async(self, extracted: ExtractedSoWData) -> EnrichedProjectData:
        self._enrichment = {}
        agent_self = self

        def lookup_client(client_name: str) -> str:
            """Look up a client by name in master data. Returns client_id, account_manager, tier or null."""
            result = _lookup_client_impl(client_name)
            if result:
                agent_self._enrichment.update(result)
            return json.dumps(result)

        def suggest_framework(project_type: str, technologies: list) -> str:
            """Suggest the best delivery framework (Agile, Hybrid, V-Model, Waterfall) for this project."""
            framework = _suggest_framework_impl(project_type, technologies)
            agent_self._enrichment["delivery_framework"] = framework
            return json.dumps(framework)

        def build_team(project_type: str, team_size: int) -> str:
            """Build a team composition list (role, count, day_rate) matching the required team size."""
            team = _build_team_impl(project_type, team_size)
            agent_self._enrichment["team_composition"] = team
            return json.dumps(team, indent=2)

        agent = AssistantAgent(
            name="MasterDataEnricher",
            model_client=_create_client(),
            tools=[lookup_client, suggest_framework, build_team],
            system_message=_SYSTEM_PROMPT,
        )

        extracted_dict = extracted.model_dump()
        await agent.run(
            task=(
                "Enrich this project data by calling lookup_client, suggest_framework, "
                f"and build_team:\n\n{json.dumps(extracted_dict, indent=2)}"
            )
        )
        await agent.close()

        # Fallback: run tools directly if agent didn't populate results
        if not self._enrichment.get("client_id"):
            result = _lookup_client_impl(extracted.client_name or "")
            if result:
                self._enrichment.update(result)

        if not self._enrichment.get("delivery_framework"):
            self._enrichment["delivery_framework"] = _suggest_framework_impl(
                extracted.project_title or "", extracted.technologies
            )

        if not self._enrichment.get("team_composition"):
            self._enrichment["team_composition"] = _build_team_impl(
                extracted.project_title or "", extracted.team_size or 4
            )

        validation_errors: list[str] = []
        if not self._enrichment.get("client_id"):
            validation_errors.append(
                f"Client '{extracted.client_name}' not found in master data."
            )

        try:
            return EnrichedProjectData(
                **extracted_dict,
                client_id=self._enrichment.get("client_id"),
                account_manager=self._enrichment.get("account_manager"),
                delivery_framework=self._enrichment.get("delivery_framework"),
                team_composition=self._enrichment.get("team_composition", []),
                validation_errors=validation_errors,
            )
        except Exception as e:
            return EnrichedProjectData(**extracted_dict, validation_errors=[str(e)])

    def enrich(self, extracted: ExtractedSoWData) -> EnrichedProjectData:
        """Synchronous wrapper — runs the async AutoGen agent."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, self._run_async(extracted))
                    return future.result()
            else:
                return loop.run_until_complete(self._run_async(extracted))
        except RuntimeError:
            return asyncio.run(self._run_async(extracted))
