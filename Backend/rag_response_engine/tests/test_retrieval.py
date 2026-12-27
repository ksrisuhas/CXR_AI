import unittest

from Backend.models.response import SearchResponse
from Backend.models.searchQuery import SearchQuery
from Backend.rag_response_engine.rag.retrieval import fuse_candidates


class RetrievalCompatibilityTests(unittest.TestCase):
    def test_old_search_request_defaults_to_all_sources(self):
        request = SearchQuery(query="How do I fix this issue?")
        self.assertEqual("all", request.source_scope)
        self.assertEqual(5, request.top_k)

    def test_old_search_response_without_sources_remains_valid(self):
        response = SearchResponse.model_validate({
            "results": [],
            "rag_response": {"question": "question", "answer": "answer"},
        })
        self.assertEqual([], response.sources)
        self.assertEqual("answered", response.rag_response.status)

    def test_fusion_combines_scopes_and_assigns_citation_contexts(self):
        candidates = [
            {"source_id": "structured:8", "source_type": "structured", "title": "Controller input", "excerpt": "Enable the action map.", "distance": 0.2, "source_rank": 1, "page_number": None},
            {"source_id": "document:3:2", "source_type": "document", "title": "XR setup.pdf", "file_name": "XR setup.pdf", "excerpt": "Pair the controller.", "distance": 0.8, "source_rank": 1, "page_number": 4},
            {"source_id": "document:3:3", "source_type": "document", "title": "XR setup.pdf", "file_name": "XR setup.pdf", "excerpt": "Restart Unity.", "distance": 0.1, "source_rank": 2, "page_number": 5},
        ]
        sources, contexts = fuse_candidates(candidates, 3)
        self.assertEqual([1, 2, 3], [source["rank"] for source in sources])
        self.assertEqual(2, sum(source["source_type"] == "document" for source in sources))
        self.assertIn("[S1]", contexts[0])
        self.assertIn("Page: 4", contexts[0])
        self.assertNotIn("document:3:2", contexts[0])


if __name__ == "__main__":
    unittest.main()
