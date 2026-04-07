"""
ReviewOrchestrator — plain Python class that runs agents 1→2→3 sequentially.
"""
from __future__ import annotations

from agents.sow_parser_agent import SoWParserAgent
from agents.master_data_agent import MasterDataAgent
from agents.project_draft_agent import ProjectDraftAgent
from models.schemas import AccelerateProject, EnrichedProjectData, SubmissionResult
from tools.accelerate_api_mock import submit_project
from tools.pdf_reader import extract_text_from_bytes, extract_text_from_pdf


class ReviewOrchestrator:
    """Orchestrates the full project-creation pipeline."""

    def __init__(self) -> None:
        self._sow_agent = SoWParserAgent()
        self._master_agent = MasterDataAgent()
        self._draft_agent = ProjectDraftAgent()

    def run_pipeline(
        self, pdf_path_or_bytes: str | bytes
    ) -> tuple[EnrichedProjectData, AccelerateProject, list[str], str]:
        """
        Run the full pipeline:
          1. Extract text from PDF
          2. Parse SoW (Agent 1)
          3. Enrich with master data (Agent 2)
          4. Validate & draft (Agent 3)

        Returns (enriched_data, draft_project, validation_errors, project_id).
        """
        # Step 0 — extract text
        if isinstance(pdf_path_or_bytes, bytes):
            pdf_text = extract_text_from_bytes(pdf_path_or_bytes)
        else:
            pdf_text = extract_text_from_pdf(pdf_path_or_bytes)

        # Step 1 — parse SoW
        extracted = self._sow_agent.parse(pdf_text)

        # Step 2 — enrich
        enriched = self._master_agent.enrich(extracted)

        # Step 3 — draft
        project, validation_errors, project_id = self._draft_agent.draft(enriched)

        return enriched, project, validation_errors, project_id

    def apply_edits(self, project: AccelerateProject, edits: dict) -> AccelerateProject:
        """Apply user edits to a draft AccelerateProject."""
        project_dict = project.model_dump()
        project_dict.update(edits)
        return AccelerateProject(**project_dict)

    def submit(self, project_id: str, project: AccelerateProject) -> SubmissionResult:
        """Submit the project to the mock Accelerate API."""
        result = submit_project(project_id, project.model_dump())
        return SubmissionResult(
            project_id=result["project_id"],
            status=result["status"],
            created_at=result["created_at"],
            accelerate_url=result["accelerate_url"],
        )
