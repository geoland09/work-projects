"""
Agent 3 — ProjectDraftAgent
Validates enriched data against the Accelerate schema and creates a draft project.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
from pathlib import Path

from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.anthropic import AnthropicChatCompletionClient
from dotenv import load_dotenv

from models.schemas import AccelerateProject, EnrichedProjectData
from tools.accelerate_api_mock import create_project

for _p in reversed([Path(__file__).parents[i] for i in range(4)]):
    if (_p / ".env").exists():
        load_dotenv(_p / ".env", override=False)

_SYSTEM_PROMPT = (
    "You are an expert at creating project records in project management systems. "
    "Given enriched project data and a schema, call the validate_and_draft tool "
    "to validate the data and prepare a draft project record. "
    "After the tool returns, reply with TERMINATE."
)

_SCHEMA_PATH = Path(__file__).parent.parent / "data" / "accelerate_schema.json"


def _create_client() -> AnthropicChatCompletionClient:
    return AnthropicChatCompletionClient(
        model="claude-sonnet-4-6",
        api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        temperature=0.1,
    )


def _load_schema() -> dict:
    with open(_SCHEMA_PATH, "r") as f:
        return json.load(f)


def _build_project_dict(enriched: dict) -> dict:
    return {
        "project_title": enriched.get("project_title"),
        "client_id": enriched.get("client_id"),
        "project_type": "Digital Transformation",
        "start_date": enriched.get("start_date"),
        "end_date": enriched.get("end_date"),
        "budget": enriched.get("budget"),
        "currency": enriched.get("currency", "GBP"),
        "delivery_framework": enriched.get("delivery_framework"),
        "project_manager": enriched.get("account_manager", "TBC"),
        "location": "London",
        "team_composition": enriched.get("team_composition", []),
        "description": (
            f"Project for {enriched.get('client_name', '')}. "
            f"Payment terms: {enriched.get('payment_terms', 'TBC')}"
        ),
        "deliverables": enriched.get("deliverables", []),
        "technologies": enriched.get("technologies", []),
        "status": "draft",
    }


def _validate_impl(enriched_data: dict, schema: dict) -> dict:
    project_dict = _build_project_dict(enriched_data)
    required = schema.get("required_fields", [])

    validation_errors: list[str] = []
    missing_fields: list[str] = []

    for field in required:
        value = project_dict.get(field)
        if value is None or value == "" or value == []:
            missing_fields.append(field)
            validation_errors.append(f"Required field '{field}' is missing or empty.")

    try:
        project = AccelerateProject(**project_dict)
    except Exception as e:
        validation_errors.append(f"Schema validation error: {e}")
        project = AccelerateProject()

    return {
        "project": project.model_dump(),
        "validation_errors": validation_errors,
        "missing_fields": missing_fields,
    }


class ProjectDraftAgent:
    """AutoGen AssistantAgent that validates data and creates a draft project."""

    def __init__(self) -> None:
        self._draft_result: dict | None = None

    async def _run_async(self, enriched: EnrichedProjectData) -> tuple[AccelerateProject, list[str], str]:
        self._draft_result = None
        schema = _load_schema()
        enriched_dict = enriched.model_dump()
        agent_self = self

        def validate_and_draft(enriched_data: dict, schema: dict) -> str:
            """Validate enriched project data against the Accelerate schema and return draft project, validation_errors, and missing_fields."""
            result = _validate_impl(enriched_data, schema)
            agent_self._draft_result = result
            return json.dumps(result, indent=2)

        agent = AssistantAgent(
            name="ProjectDrafter",
            model_client=_create_client(),
            tools=[validate_and_draft],
            system_message=_SYSTEM_PROMPT,
        )

        await agent.run(
            task=(
                "Call validate_and_draft with the following enriched data and schema:\n\n"
                f"Enriched data: {json.dumps(enriched_dict, indent=2)}\n\n"
                f"Schema: {json.dumps(schema, indent=2)}"
            )
        )
        await agent.close()

        # Fallback
        if self._draft_result is None:
            self._draft_result = _validate_impl(enriched_dict, schema)

        project_dict = self._draft_result.get("project", {})
        validation_errors = self._draft_result.get("validation_errors", [])

        create_result = create_project(project_dict)
        project_id = create_result["project_id"]

        try:
            project = AccelerateProject(**project_dict)
        except Exception:
            project = AccelerateProject()

        return project, validation_errors, project_id

    def draft(self, enriched: EnrichedProjectData) -> tuple[AccelerateProject, list[str], str]:
        """Synchronous wrapper — runs the async AutoGen agent."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, self._run_async(enriched))
                    return future.result()
            else:
                return loop.run_until_complete(self._run_async(enriched))
        except RuntimeError:
            return asyncio.run(self._run_async(enriched))
