import unittest

from scripts.evaluate_relevance import choose_threshold, evaluate


class RelevanceEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.queries = [
            {"id": "positive", "relevant": ["a"]},
            {"id": "negative", "relevant": []},
        ]
        self.rankings = {
            "positive": [("a", 0.3), ("b", 0.8)],
            "negative": [("b", 0.7), ("a", 0.9)],
        }

    def test_threshold_keeps_hits_and_rejects_negative(self):
        distance = choose_threshold(self.queries, self.rankings)
        metrics = evaluate(self.queries, self.rankings, distance)
        self.assertEqual(1, metrics["positive_hit_rate"])
        self.assertEqual(1, metrics["negative_abstention_rate"])
        self.assertEqual(1, metrics["mrr_at_k"])

    def test_calibration_requires_both_query_types(self):
        with self.assertRaises(ValueError):
            choose_threshold(self.queries[:1], self.rankings)

    def test_invalid_distance_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(self.queries, self.rankings, 2.1)


if __name__ == "__main__":
    unittest.main()
