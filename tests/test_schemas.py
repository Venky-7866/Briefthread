import pytest
from pydantic import ValidationError

from backend.app.schemas import AnalysisResult, EvidenceFinding


def test_analysis_rejects_finding_in_the_wrong_category():
    with pytest.raises(ValidationError, match="status='confirmed'"):
        AnalysisResult(
            project_title="Bakery",
            summary="Candidate summary.",
            confirmed=[
                EvidenceFinding(
                    text="Bakery website",
                    source_quote="Bakery website",
                    explanation="Exact quote.",
                    status="missing",
                )
            ],
        )


def test_analysis_uses_empty_lists_for_omitted_categories():
    result = AnalysisResult(
        project_title="Bakery",
        summary="Candidate summary.",
    )
    assert result.confirmed == []
    assert result.ambiguous == []
    assert result.missing == []
    assert result.conflicts == []
    assert result.questions == []
