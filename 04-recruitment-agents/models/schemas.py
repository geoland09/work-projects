"""
Pydantic v2 data models for the Recruitment Agents pipeline.
"""

from typing import Literal
from pydantic import BaseModel, Field, field_validator


class CandidateMatch(BaseModel):
    """Result of matching a candidate's resume against a job description."""

    name: str = Field(..., description="Full name of the candidate")
    overall_score: int = Field(
        ..., ge=0, le=100, description="Match score from 0 to 100"
    )
    matched_skills: list[str] = Field(
        default_factory=list, description="Skills found in both resume and JD"
    )
    missing_skills: list[str] = Field(
        default_factory=list, description="Required JD skills absent from resume"
    )
    experience_years: int = Field(
        ..., ge=0, description="Total years of relevant professional experience"
    )
    recommendation: str = Field(
        ..., description="HR recommendation: 'Strong Hire', 'Consider', or 'Reject'"
    )

    @field_validator("recommendation")
    @classmethod
    def validate_recommendation(cls, v: str) -> str:
        allowed = {"Strong Hire", "Consider", "Reject"}
        if v not in allowed:
            raise ValueError(f"recommendation must be one of {allowed}, got '{v}'")
        return v


class InterviewQuestion(BaseModel):
    """A single technical interview question."""

    question_id: str = Field(..., description="Unique identifier, e.g. 'Q01'")
    question_text: str = Field(..., description="The full text of the question")
    skill_tested: str = Field(..., description="Primary skill or topic being tested")
    difficulty: Literal["easy", "medium", "hard"] = Field(
        ..., description="Difficulty level of the question"
    )
    expected_points: list[str] = Field(
        default_factory=list,
        description="Key points an ideal answer should cover",
    )


class AnswerEvaluation(BaseModel):
    """Evaluation of a candidate's answer to one interview question."""

    question_id: str = Field(..., description="ID matching an InterviewQuestion")
    question_text: str = Field(..., description="The question that was asked")
    candidate_answer: str = Field(..., description="The candidate's raw answer text")
    score: int = Field(..., ge=0, le=10, description="Score from 0 to 10")
    feedback: str = Field(..., description="Qualitative feedback on the answer")
    improvements: list[str] = Field(
        default_factory=list,
        description="Specific areas or points the candidate should improve",
    )


class LearningPlan(BaseModel):
    """Personalised learning plan addressing a candidate's skill gaps."""

    candidate_name: str = Field(..., description="Full name of the candidate")
    skill_gaps: list[str] = Field(
        ..., description="Skills the candidate needs to develop"
    )
    resources: list[dict] = Field(
        default_factory=list,
        description="Selected learning resources, each as a dict from learning_resources.json",
    )
    timeline_weeks: int = Field(
        ..., ge=1, description="Total recommended duration of the plan in weeks"
    )
    weekly_plan: list[str] = Field(
        default_factory=list,
        description="Week-by-week breakdown of learning activities",
    )
