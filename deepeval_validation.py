import logging
import os

logger = logging.getLogger(__name__)


def validation_enabled():
    return os.getenv("DEEPEVAL_VALIDATION_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def validate_answer(question, answer, retrieval_context):
    """Validate an answer with DeepEval when the optional runtime is enabled."""
    try:
        from deepeval.metrics import (
            AnswerRelevancyMetric,
            BiasMetric,
            FaithfulnessMetric,
            HallucinationMetric,
            ToxicityMetric,
        )
        from deepeval.test_case import LLMTestCase
    except ImportError:
        logger.exception("DeepEval validation is enabled but deepeval is not installed")
        return None

    contexts = [context for context in retrieval_context if context and context.strip()]
    if not contexts:
        logger.warning("DeepEval validation skipped: no retrieval context was available")
        return None

    test_case = LLMTestCase(
        input=question,
        actual_output=answer,
        context=contexts,
        retrieval_context=contexts,
    )
    metrics = [
        AnswerRelevancyMetric(threshold=0.7),
        FaithfulnessMetric(threshold=0.7),
        HallucinationMetric(threshold=0.5),
        BiasMetric(threshold=0.5),
        ToxicityMetric(threshold=0.5),
    ]

    results = []
    for metric in metrics:
        metric.measure(test_case)
        results.append(
            {
                "name": metric.__class__.__name__,
                "score": metric.score,
                "success": metric.success,
                "reason": metric.reason,
            }
        )

    failed = [result["name"] for result in results if not result["success"]]
    if failed:
        logger.warning(
            "DeepEval validation failed for %s: %s",
            ", ".join(failed),
            "; ".join(
                f"{result['name']}={result['reason']}"
                for result in results
                if not result["success"]
            ),
        )
    return results
