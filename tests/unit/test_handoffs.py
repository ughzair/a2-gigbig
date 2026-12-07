import pytest
from pydantic import ValidationError

from agent.handoffs import RiskReport


def test_risk_score_is_bounded():
    with pytest.raises(ValidationError):
        RiskReport(score=1.5, explanation="x")
