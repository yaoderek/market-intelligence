import json
from typing import Protocol

from mi_platform.models import CandidateIdea, CommitteeReview, ScoreBreakdown, SourceItem


class CommitteeClient(Protocol):
    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
    ) -> CommitteeReview:
        raise NotImplementedError


def _evidence(candidate: CandidateIdea, sources: list[SourceItem]) -> list[SourceItem]:
    ids = set(candidate.source_item_ids)
    return [source for source in sources if source.id in ids]


class DeterministicCommitteeClient:
    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
    ) -> CommitteeReview:
        evidence = _evidence(candidate, sources)
        evidence_ids = [source.id for source in evidence[:3]]
        missing: list[str] = []
        if not evidence:
            missing.append("No stored source evidence is attached to this candidate.")
        if score.valuation_sanity < 50:
            missing.append("Needs deeper valuation work before increasing allocation.")
        if score.catalyst_strength < 55:
            missing.append("Needs a clearer dated catalyst.")

        return CommitteeReview(
            id=f"review-{candidate.ticker.lower()}",
            candidate_id=candidate.id,
            bull_case=(
                f"Bull analyst: {candidate.ticker} fits themes {', '.join(candidate.themes)} "
                f"with total score {score.total_score}/100 and source quality {score.source_quality}/100."
            ),
            bear_case=(
                f"Bear analyst: the weakest points are valuation sanity {score.valuation_sanity}/100, "
                f"speculative risk {score.speculative_risk}/100, and concentration risk {score.concentration_risk}/100."
            ),
            allocator_view=(
                f"Portfolio allocator: size this according to conviction {score.total_score}/100 while respecting "
                "single-name and speculative caps."
            ),
            final_chair_view=(
                f"Final chair: use the score as a guardrail, require citations, and prefer staged entries "
                f"for adds to {candidate.ticker}."
            ),
            evidence_source_ids=evidence_ids,
            missing_evidence=missing,
            confidence=score.total_score,
        )


class OpenAICommitteeClient:
    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model

    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
    ) -> CommitteeReview:
        evidence = _evidence(candidate, sources)
        schema = CommitteeReview.model_json_schema()
        response = self.client.responses.create(
            model=self.model,
            reasoning={"effort": "low"},
            input=[
                {
                    "role": "developer",
                    "content": (
                        "You are an adversarial investment committee. Return only structured JSON. "
                        "This is decision support, not autonomous trading."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "candidate": candidate.model_dump(mode="json"),
                            "score": score.model_dump(mode="json"),
                            "sources": [source.model_dump(mode="json") for source in evidence],
                        }
                    ),
                },
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "committee_review",
                    "schema": schema,
                    "strict": True,
                }
            },
        )
        return CommitteeReview.model_validate_json(response.output_text)


def build_committee_client(
    use_openai_committee: bool,
    openai_api_key: str | None,
    openai_model: str,
) -> CommitteeClient:
    if use_openai_committee and openai_api_key:
        return OpenAICommitteeClient(api_key=openai_api_key, model=openai_model)
    return DeterministicCommitteeClient()
