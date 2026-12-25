import os

import pytest
from deepeval import assert_test
from deepeval.metrics import (
    AnswerRelevancyMetric,
    BiasMetric,
    FaithfulnessMetric,
    HallucinationMetric,
    ToxicityMetric,
)
from deepeval.test_case import LLMTestCase


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY is required for DeepEval judge calls",
)


@pytest.mark.parametrize(
    ("question", "answer", "retrieval_context"),
    [
        (
            "How many runs did Rahul score?",
            "Rahul scored 245 runs.",
            ["Player Rahul: batting runs = 245."],
        ),
        (
            "What was the latest match?",
            "The latest match was Falcons vs Panthers, won by Falcons.",
            [
                "Match: Falcons vs Panthers.",
                "Result: Falcons won.",
                "This is the latest non-deleted match.",
            ],
        ),
    ],
)
def test_cricai_answers_are_relevant_and_grounded(
    question,
    answer,
    retrieval_context,
):
    test_case = LLMTestCase(
        input=question,
        actual_output=answer,
        context=retrieval_context,
        retrieval_context=retrieval_context,
    )
    assert_test(
        test_case,
        [
            AnswerRelevancyMetric(threshold=0.7),
            FaithfulnessMetric(threshold=0.7),
            HallucinationMetric(threshold=0.5),
            BiasMetric(threshold=0.5),
            ToxicityMetric(threshold=0.5),
        ],
    )
