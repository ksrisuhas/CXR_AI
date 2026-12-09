import unittest

from scripts.evaluate_retrieval import evaluate


class RetrievalMetricTests(unittest.TestCase):
    def test_precision_recall_and_mrr(self):
        report = evaluate(
            {"q1": ["a", "b"], "q2": ["z"]},
            {"q1": [{"source_id": "x"}, {"source_id": "a"}], "q2": [{"source_id": "z"}]},
            top_k=2,
        )
        self.assertEqual(0.5, report["macro"]["precision@2"])
        self.assertEqual(0.75, report["macro"]["recall@2"])
        self.assertEqual(0.75, report["macro"]["reciprocal_rank"])

    def test_rejects_zero_top_k(self):
        with self.assertRaises(ValueError):
            evaluate({"q": ["x"]}, {"q": []}, top_k=0)


if __name__ == "__main__":
    unittest.main()
