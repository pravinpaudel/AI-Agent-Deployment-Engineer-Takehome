import unittest

from story_engine import (
    EngineResult,
    EngineScores,
    classify_category,
    run_engine,
)


class FakeCaller:
    """
    Deterministic fake LLM with a fixed queue of responses.
    """

    def __init__(self, responses):
        self._responses = list(responses)

    def __call__(self, *, messages, max_tokens, temperature):
        if not self._responses:
            raise AssertionError("No more fake responses available.")
        return self._responses.pop(0)


class StoryEngineTests(unittest.TestCase):
    def test_classifier_fallback_on_non_json(self):
        caller = FakeCaller(["not json"])
        category, reason = classify_category("hello", call_model=caller)
        self.assertEqual(category, "everyday")
        self.assertTrue(reason)

    def test_run_engine_uses_best_so_far_when_never_passes(self):
        # Sequence:
        # 1) classifier json -> fantasy
        # 2) generate story #1
        # 3) judge #1 (low)
        # 4) revise story #2
        # 5) judge #2 (still low but better)
        # 6) revise story #3
        # 7) judge #3 (worse)
        # 8) final safety gate check -> always safe
        responses = [
            '{"category":"fantasy","reason":"magic"}',
            "Title\n\ndraft1\n\nGoodnight.",
            '{"overall":3,"subscores":{"age_fit":5,"coherence":5,"coziness":5,"creativity":5,"ending":5,"safety":10},"must_fix":["x"],"rewrite_instructions":["y"]}',
            "Title\n\ndraft2\n\nGoodnight.",
            '{"overall":6,"subscores":{"age_fit":6,"coherence":6,"coziness":6,"creativity":6,"ending":6,"safety":10},"must_fix":["x"],"rewrite_instructions":["y"]}',
            "Title\n\ndraft3\n\nGoodnight.",
            '{"overall":2,"subscores":{"age_fit":2,"coherence":2,"coziness":2,"creativity":2,"ending":2,"safety":10},"must_fix":["x"],"rewrite_instructions":["y"]}',
            # final_safety_gate after loop (best story) -> safe
            '{"safe": true, "reasons": []}',
        ]
        caller = FakeCaller(responses)
        result = run_engine("request", call_model=caller)
        self.assertIsInstance(result, EngineResult)
        self.assertEqual(result.attempts_used, 3)
        self.assertFalse(result.passed)
        self.assertIn("draft2", result.story)

    def test_run_engine_passes_on_first_attempt(self):
        responses = [
            '{"category":"everyday","reason":"home"}',
            "Title\n\nCozy story.\n\nGoodnight.",
            '{"overall":9,"subscores":{"age_fit":9,"coherence":9,"coziness":9,"creativity":7,"ending":9,"safety":10},"must_fix":[],"rewrite_instructions":[]}',
            # final safety gate
            '{"safe": true, "reasons": []}',
        ]
        caller = FakeCaller(responses)
        result = run_engine("request", call_model=caller)
        self.assertTrue(result.passed)
        self.assertEqual(result.attempts_used, 1)
        self.assertIsInstance(result.final_scores, EngineScores)


if __name__ == "__main__":
    unittest.main()
