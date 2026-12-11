from typing import Literal
from pydantic import BaseModel, Field, field_validator

FindingStatus = Literal["confirmed", "ambiguous", "missing", "conflict"]

class EvidenceFinding(BaseModel):
    text: str = Field(min_length=1)
    source_quote: str = ""
    explanation: str = ""
    status: FindingStatus

class Interpretation(BaseModel):
    label: str
    meaning: str
    deliverables: list[str] = []
    dependencies: list[str] = []
    effort: Literal["low", "medium", "high"] = "medium"

class Ambiguity(BaseModel):
    phrase: str
    source_quote: str
    why_it_matters: str
    interpretations: list[Interpretation] = Field(min_length=2, max_length=4)

class ClarificationQuestion(BaseModel):
    prompt: str
    rationale: str
    options: list[str] = []
    impact: Literal["high", "medium", "low"] = "medium"

class AnalysisResult(BaseModel):
    project_title: str = "Untitled project"
    summary: str
    confirmed: list[EvidenceFinding] = []
    ambiguous: list[Ambiguity] = []
    missing: list[EvidenceFinding] = []
    conflicts: list[EvidenceFinding] = []
    questions: list[ClarificationQuestion] = []

class CreateProjectRequest(BaseModel):
    message: str = Field(min_length=20, max_length=12000)
    title: str | None = Field(default=None, max_length=120)

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value):
        if not value.strip():
            raise ValueError("Please paste a client message.")
        return value.strip()

class ClientAnswerRequest(BaseModel):
    client_name: str = Field(default="Client", max_length=80)
    answer: str = Field(min_length=1, max_length=2000)

class ReviewAnswerRequest(BaseModel):
    approved: bool
    edited_answer: str | None = Field(default=None, max_length=2000)
