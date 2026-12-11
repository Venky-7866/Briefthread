from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


FindingStatus = Literal["confirmed", "ambiguous", "missing", "conflict"]
ImpactLevel = Literal["high", "medium", "low"]


class EvidenceFinding(StrictModel):
    text: str = Field(min_length=1, max_length=1000)
    source_quote: str = Field(default="", max_length=2000)
    explanation: str = Field(default="", max_length=2000)
    status: FindingStatus
    source_start: int | None = Field(default=None, ge=0)
    source_end: int | None = Field(default=None, ge=0)

    @field_validator("text")
    @classmethod
    def evidence_text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Evidence text cannot be blank.")
        return value


class Interpretation(StrictModel):
    label: str = Field(min_length=1, max_length=120)
    meaning: str = Field(min_length=1, max_length=1000)
    deliverables: list[str] = Field(default_factory=list, max_length=20)
    dependencies: list[str] = Field(default_factory=list, max_length=20)
    acceptance_criteria: list[str] = Field(default_factory=list, max_length=30)
    effort: Literal["low", "medium", "high"] = "medium"

    @field_validator("label", "meaning")
    @classmethod
    def interpretation_text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Interpretation labels and meanings cannot be blank.")
        return value.strip()

    @field_validator("deliverables", "dependencies", "acceptance_criteria")
    @classmethod
    def clean_scope_items(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if any(len(value) > 500 for value in cleaned):
            raise ValueError("Scope items must be 500 characters or fewer.")
        return cleaned


class Ambiguity(StrictModel):
    phrase: str = Field(min_length=1, max_length=250)
    source_quote: str = Field(min_length=1, max_length=2000)
    why_it_matters: str = Field(min_length=1, max_length=2000)
    interpretations: list[Interpretation] = Field(min_length=2, max_length=4)
    source_start: int | None = Field(default=None, ge=0)
    source_end: int | None = Field(default=None, ge=0)

    @field_validator("phrase", "why_it_matters")
    @classmethod
    def ambiguity_text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Ambiguity text cannot be blank.")
        return value.strip()


class ClarificationQuestion(StrictModel):
    prompt: str = Field(min_length=1, max_length=500)
    rationale: str = Field(default="", max_length=2000)
    options: list[str] = Field(default_factory=list, max_length=20)
    impact: ImpactLevel = "medium"

    @field_validator("prompt")
    @classmethod
    def question_prompt_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question prompt cannot be blank.")
        return cleaned

    @field_validator("options")
    @classmethod
    def clean_question_options(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if any(len(value) > 500 for value in cleaned):
            raise ValueError("Question options must be 500 characters or fewer.")
        return cleaned


class AnalysisResult(StrictModel):
    project_title: str = Field(default="Untitled project", max_length=120)
    summary: str = Field(min_length=1, max_length=3000)
    confirmed: list[EvidenceFinding] = Field(default_factory=list, max_length=50)
    ambiguous: list[Ambiguity] = Field(default_factory=list, max_length=30)
    missing: list[EvidenceFinding] = Field(default_factory=list, max_length=50)
    conflicts: list[EvidenceFinding] = Field(default_factory=list, max_length=30)
    questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def categories_match_finding_status(self):
        expected = {
            "confirmed": "confirmed",
            "missing": "missing",
            "conflicts": "conflict",
        }
        for category, status in expected.items():
            findings = getattr(self, category)
            if any(item.status != status for item in findings):
                raise ValueError(
                    f"Every item in {category} must have status='{status}'."
                )
        return self


class CreateProjectRequest(StrictModel):
    message: str = Field(min_length=20, max_length=12000)
    title: str | None = Field(default=None, max_length=120)

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if len(value.strip()) < 20:
            raise ValueError("Please paste a client message with at least 20 non-space characters.")
        # Preserve the exact submitted message; do not trim leading/trailing whitespace.
        return value

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ClientAnswerRequest(StrictModel):
    client_name: str = Field(default="Client", max_length=80)
    answer: str = Field(min_length=1, max_length=2000)

    @field_validator("answer")
    @classmethod
    def answer_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Please enter an answer.")
        return cleaned

    @field_validator("client_name")
    @classmethod
    def clean_client_name(cls, value: str) -> str:
        return value.strip() or "Client"


class ReviewAnswerRequest(StrictModel):
    approved: bool
    edited_answer: str | None = Field(default=None, max_length=2000)


class UpdateQuestionRequest(StrictModel):
    prompt: str = Field(min_length=1, max_length=500)
    rationale: str = Field(default="", max_length=2000)
    options: list[str] = Field(default_factory=list, max_length=20)
    impact: ImpactLevel

    @field_validator("prompt")
    @classmethod
    def prompt_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question prompt cannot be blank.")
        return cleaned

    @field_validator("options")
    @classmethod
    def clean_options(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if any(len(value) > 500 for value in cleaned):
            raise ValueError("Each answer option must be 500 characters or fewer.")
        return cleaned


