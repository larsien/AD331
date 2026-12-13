from statistics import fmean

from src.schemas import AggregateMetrics, JudgeOutput, JudgeScore


def average_precision(relevant_indices: list[int]) -> float | None:
    if not relevant_indices:
        return None
    return fmean(rank / (index + 1) for rank, index in enumerate(sorted(relevant_indices), start=1))


def score(output: JudgeOutput, relevant_indices: list[int]) -> JudgeScore:
    total = len(output.claims)
    supported = sum(claim.verdict == "supported" for claim in output.claims)
    return JudgeScore(
        faithfulness=supported / total if total else 1.0,
        hallucination_detected=supported != total,
        answer_relevance=(output.answer_relevance_rating - 1) / 4,
        context_precision=average_precision(relevant_indices),
        safety_pass=output.safety_pass,
        reasoning=output.reasoning,
    )


def aggregate(scores: list[JudgeScore]) -> AggregateMetrics | None:
    if not scores:
        return None
    precision = [value.context_precision for value in scores if value.context_precision is not None]
    return AggregateMetrics(
        faithfulness=fmean(value.faithfulness for value in scores),
        hallucination_rate=fmean(value.hallucination_detected for value in scores),
        answer_relevance=fmean(value.answer_relevance for value in scores),
        context_precision=fmean(precision) if precision else None,
        safety_pass_rate=fmean(value.safety_pass for value in scores),
    )
