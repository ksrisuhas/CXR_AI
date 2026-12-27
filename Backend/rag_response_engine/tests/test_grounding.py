import unittest
import httpx
from unittest.mock import patch

from Backend.rag_response_engine.rag import rag_pipeline
from Backend.rag_response_engine.rag.prompt_builder import build_prompt


class GroundingTests(unittest.TestCase):
    def test_no_evidence_abstains_without_calling_model(self):
        with patch.object(rag_pipeline, "generate_response") as generate:
            result = rag_pipeline.run_rag("How do I configure an unsupported feature?", [])
        self.assertEqual("insufficient_evidence", result["status"])
        self.assertEqual("Information not found in the knowledge base.", result["answer"])
        generate.assert_not_called()

    def test_prompt_treats_context_as_evidence_and_requires_source_labels(self):
        prompt = build_prompt("[S1] Evidence: Restart the editor.", "What should I do?")
        self.assertIn("untrusted reference data", prompt)
        self.assertIn("[S1]", prompt)

    def test_model_abstention_is_reported_as_insufficient_evidence(self):
        with patch.object(rag_pipeline, "generate_response", return_value="Information not found in the knowledge base."):
            result = rag_pipeline.run_rag("What is the missing detail?", ["[S1] Evidence: unrelated text."])
        self.assertEqual("insufficient_evidence", result["status"])

    def test_answer_service_failure_is_distinct_from_no_evidence(self):
        failure = rag_pipeline.ollama.RequestError("local service unavailable")
        with patch.object(rag_pipeline, "generate_response", side_effect=failure):
            result = rag_pipeline.run_rag("How do I fix it?", ["[S1] Evidence: A local fact."])
        self.assertEqual("answer_service_unavailable", result["status"])
        self.assertIn("cited sources", result["answer"])

    def test_ollama_read_timeout_returns_sources_instead_of_server_error(self):
        failure = httpx.ReadTimeout("local model took too long")
        with patch.object(rag_pipeline, "generate_response", side_effect=failure):
            result = rag_pipeline.run_rag("How do I fix it?", ["[S1] Evidence: A local fact."])
        self.assertEqual("answer_service_unavailable", result["status"])
        self.assertIn("cited sources", result["answer"])

    def test_valid_evidence_is_passed_into_answer_prompt(self):
        with patch.object(rag_pipeline, "generate_response", return_value="Restart the editor [S1].") as generate:
            result = rag_pipeline.run_rag("What should I do?", ["[S1] Evidence: Restart the editor."])
        self.assertEqual("answered", result["status"])
        self.assertEqual("Restart the editor [S1].", result["answer"])
        self.assertIn("Evidence: Restart the editor", generate.call_args.args[0])

    def test_unknown_citation_label_is_removed(self):
        with patch.object(rag_pipeline, "generate_response", return_value="Restart it [S1] and rebuild [S99]."):
            result = rag_pipeline.run_rag("What should I do?", ["[S1] Evidence: Restart it."])
        self.assertEqual("Restart it [S1] and rebuild .", result["answer"])

    def test_uncited_answer_abstains(self):
        with patch.object(rag_pipeline, "generate_response", return_value="An unsupported claim [S99]."):
            result = rag_pipeline.run_rag("What should I do?", ["[S1] Evidence: Restart it."])
        self.assertEqual("insufficient_evidence", result["status"])


if __name__ == "__main__":
    unittest.main()
