import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import ProgrammingError

from Backend.main import app, db_con, sort_structured_entries, structured_filter
from Backend.models.searchQuery import SearchQuery
from pydantic import ValidationError


class FakeQuery:
    def __init__(self, rows, error=None):
        self.rows = rows
        self.error = error

    def filter(self, *_args):
        return self

    def join(self, *_args):
        return self

    def order_by(self, *_args):
        return self

    def limit(self, *_args):
        return self

    def all(self):
        if self.error:
            raise self.error
        return self.rows


class FakeDatabase:
    def __init__(self, distance=0.35, missing_document_schema=False):
        self.structured = SimpleNamespace(
            id=7, title="Controller input", category="XR", problem="Input action is not detected",
            solution="Enable the action map.", codeSnippet="", tags=["controller"],
        )
        self.chunk = SimpleNamespace(content="Pair the controller with the active input profile.", chunk_index=0, page_number=2)
        self.document = SimpleNamespace(id=3, file_name="XR setup.pdf")
        self.distance = distance
        self.missing_document_schema = missing_document_schema

    def query(self, *entities):
        if self.missing_document_schema and getattr(entities[0], "__tablename__", "") == "knowledge_chunks":
            # Real SQLAlchemy queries are lazy: the missing-column error is
            # raised by .all(), after query construction has returned.
            error = ProgrammingError(
                "document schema not migrated", {}, Exception("missing document_id")
            )
            return FakeQuery([], error=error)
        if len(entities) == 2 and getattr(entities[0], "__tablename__", "") == "knowledge_base":
            return FakeQuery([(self.structured, self.distance)])
        return FakeQuery([(self.chunk, self.document, self.distance)])

    def rollback(self):
        pass


class SearchApiTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDatabase()

        def override_db():
            yield self.db

        app.dependency_overrides[db_con] = override_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_legacy_search_request_returns_structured_and_document_citations(self):
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.run_rag",
            return_value={"question": "How do I fix controller input?", "answer": "Enable the action map [S1].", "status": "answered"},
        ) as run_rag:
            response = self.client.post("/search", json={"query": "How do I fix controller input?"})
        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual(7, body["results"][0]["id"])
        self.assertEqual({"structured", "document"}, {source["source_type"] for source in body["sources"]})
        pdf = next(source for source in body["sources"] if source["source_type"] == "document")
        self.assertEqual(2, pdf["page_number"])
        self.assertIn("[S1]", "\n".join(run_rag.call_args.args[1]))

    def test_documents_only_scope_preserves_empty_legacy_results(self):
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.run_rag", return_value={"question": "A document question", "answer": "Found [S1].", "status": "answered"},
        ):
            response = self.client.post("/search", json={
                "query": "A document question", "source_scope": "documents", "top_k": 3,
            })
        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual([], body["results"])
        self.assertEqual("document", body["sources"][0]["source_type"])

    def test_distance_threshold_abstains_without_evidence(self):
        self.db = FakeDatabase(distance=1.3)
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.run_rag",
            return_value={"question": "How do I fix controller input?", "answer": "Information not found in the knowledge base.", "status": "insufficient_evidence"},
        ) as run_rag:
            response = self.client.post("/search", json={"query": "How do I fix controller input?"})
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["sources"])
        self.assertEqual("insufficient_evidence", response.json()["rag_response"]["status"])
        run_rag.assert_called_once_with("How do I fix controller input?", [])

    def test_abstention_hides_unrelated_candidates(self):
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.run_rag", return_value={
                "question": "What is the missing detail?",
                "answer": "Information not found in the knowledge base.",
                "status": "insufficient_evidence",
            },
        ):
            response = self.client.post("/search", json={"query": "What is the missing detail?"})
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["sources"])
        self.assertEqual([], response.json()["results"])

    def test_filter_requires_value_and_accepts_legacy_empty_field(self):
        with self.assertRaises(ValidationError):
            SearchQuery(query="Find controller input", filter_field="tags")
        self.assertIsNone(SearchQuery(query="Find controller input", filter_field="").filter_field)
        self.assertIsNotNone(structured_filter("tags", "XR"))

    def test_structured_sort_uses_id_or_title(self):
        entries = [SimpleNamespace(id=2, title="Beta"), SimpleNamespace(id=1, title="Alpha")]
        self.assertEqual([1, 2], [e.id for e in sort_structured_entries(entries, "title")])
        self.assertEqual([2, 1], [e.id for e in sort_structured_entries(entries, "newest")])
        self.assertEqual([1, 2], [e.id for e in sort_structured_entries(entries, "oldest")])

    def test_structured_filter_is_forwarded_and_sort_is_accepted(self):
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.structured_filter", wraps=structured_filter
        ) as build_filter, patch("Backend.main.run_rag", return_value={
            "question": "Find controller input", "answer": "Enable the action map [S1].", "status": "answered"
        }):
            response = self.client.post("/search", json={
                "query": "Find controller input", "source_scope": "structured",
                "filter_field": "tags", "filter_value": "XR", "result_sort": "title",
            })
        self.assertEqual(200, response.status_code)
        build_filter.assert_called_once_with("tags", "XR")
        self.assertTrue(all(source["source_type"] == "structured" for source in response.json()["sources"]))

    def test_structured_search_survives_before_document_migration(self):
        self.db = FakeDatabase(missing_document_schema=True)
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.run_rag",
            return_value={"question": "How do I fix controller input?", "answer": "Enable actions [S1].", "status": "answered"},
        ):
            response = self.client.post("/search", json={"query": "How do I fix controller input?"})
        self.assertEqual(200, response.status_code)
        self.assertEqual(7, response.json()["results"][0]["id"])
        self.assertEqual("schema_migration_required", response.json()["document_search_status"])

    def test_documents_only_search_abstains_before_document_migration(self):
        self.db = FakeDatabase(missing_document_schema=True)
        with patch("Backend.main.generate_embedding", return_value=[0.0] * 384), patch(
            "Backend.main.run_rag",
            return_value={
                "question": "What does the document say?",
                "answer": "Information not found in the knowledge base.",
                "status": "insufficient_evidence",
            },
        ) as run_rag:
            response = self.client.post("/search", json={
                "query": "What does the document say?", "source_scope": "documents",
            })

        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual([], body["results"])
        self.assertEqual([], body["sources"])
        self.assertEqual("schema_migration_required", body["document_search_status"])
        self.assertEqual("insufficient_evidence", body["rag_response"]["status"])
        run_rag.assert_called_once_with("What does the document say?", [])


if __name__ == "__main__":
    unittest.main()
