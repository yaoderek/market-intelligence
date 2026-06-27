import json
from uuid import uuid4
from typing import Protocol

from mi_platform.config import Settings, get_settings
from mi_platform.models import CandidateIdea, CommitteeReview, ScoreBreakdown, SourceItem
from mi_platform.scoring import (
    MISSING_PENALTY_WARNING_THRESHOLD,
    SOURCE_QUALITY_WARNING_THRESHOLD,
)


class CommitteeClient(Protocol):
    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
        run_id: str | None = None,
    ) -> CommitteeReview:
        raise NotImplementedError


def _evidence(candidate: CandidateIdea, sources: list[SourceItem]) -> list[SourceItem]:
    ids = set(candidate.source_item_ids)
    return [source for source in sources if source.id in ids]


def _missing_evidence_messages(score: ScoreBreakdown, evidence_count: int) -> list[str]:
    missing: list[str] = []
    if evidence_count == 0:
        missing.append("No stored source evidence is attached to this candidate.")
    elif evidence_count == 1:
        missing.append(
            "Only one stored source is attached; "
            "gather more independent evidence before increasing allocation."
        )

    if score.source_quality < SOURCE_QUALITY_WARNING_THRESHOLD or (
        score.missing_evidence_penalty > MISSING_PENALTY_WARNING_THRESHOLD
    ):
        missing.append(
            f"Source quality is only {score.source_quality}/100 and missing evidence penalty is "
            f"{score.missing_evidence_penalty}/100; gather more independent evidence "
            "before increasing allocation."
        )

    if score.catalyst_strength < 55:
        missing.append("Needs a clearer dated catalyst.")
    if score.valuation_sanity < 50:
        missing.append("Needs deeper valuation work before increasing allocation.")
    return missing


def _review_id(candidate: CandidateIdea, run_id: str | None) -> str:
    run_part = run_id or uuid4().hex[:12]
    return f"review-{run_part}-{candidate.ticker.lower()}"


def _normalize_committee_review(
    review: CommitteeReview,
    candidate: CandidateIdea,
    evidence: list[SourceItem],
    run_id: str | None,
) -> CommitteeReview:
    attached_ids = [source.id for source in evidence]
    attached_id_set = set(attached_ids)
    filtered_ids = [source_id for source_id in review.evidence_source_ids if source_id in attached_id_set]
    missing = list(review.missing_evidence)
    if len(filtered_ids) != len(review.evidence_source_ids):
        missing.append(
            "Model cited sources outside the stored evidence set; invalid citations were removed."
        )

    return review.model_copy(
        update={
            "id": _review_id(candidate, run_id),
            "candidate_id": candidate.id,
            "evidence_source_ids": filtered_ids,
            "missing_evidence": missing,
        }
    )


class DeterministicCommitteeClient:
    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
        run_id: str | None = None,
    ) -> CommitteeReview:
        evidence = _evidence(candidate, sources)
        evidence_ids = [source.id for source in evidence[:3]]
        missing = _missing_evidence_messages(score, len(evidence))
        evidence_warning = (
            " Evidence is insufficient to increase allocation yet." if missing else ""
        )

        return CommitteeReview(
            id=_review_id(candidate, run_id),
            candidate_id=candidate.id,
            bull_case=(
                f"Bull analyst: {candidate.ticker} fits themes {', '.join(candidate.themes)} "
                f"with total score {score.total_score}/100 and source quality "
                f"{score.source_quality}/100."
            ),
            bear_case=(
                f"Bear analyst: the weakest points are valuation sanity "
                f"{score.valuation_sanity}/100, speculative risk {score.speculative_risk}/100, "
                f"and concentration risk {score.concentration_risk}/100."
            ),
            allocator_view=(
                f"Portfolio allocator: size this according to conviction "
                f"{score.total_score}/100 while respecting single-name and speculative caps."
            ),
            final_chair_view=(
                f"Final chair: use the score as a guardrail, require citations, and prefer "
                f"staged entries for adds to {candidate.ticker}.{evidence_warning}"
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
        run_id: str | None = None,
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
        parsed = CommitteeReview.model_validate_json(response.output_text)
        return _normalize_committee_review(parsed, candidate, evidence, run_id)


def build_committee_client(
    settings: Settings | None = None,
    *,
    use_openai_committee: bool | None = None,
    openai_api_key: str | None = None,
    openai_model: str | None = None,
) -> CommitteeClient:
    active_settings = settings or get_settings()
    active_use_openai_committee = (
        active_settings.use_openai_committee
        if use_openai_committee is None
        else use_openai_committee
    )
    active_api_key = (
        active_settings.openai_api_key if openai_api_key is None else openai_api_key
    )
    active_model = active_settings.openai_model if openai_model is None else openai_model

    if active_use_openai_committee and active_api_key:
        return OpenAICommitteeClient(api_key=active_api_key, model=active_model)
    return DeterministicCommitteeClient()
