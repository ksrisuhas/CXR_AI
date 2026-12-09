import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import ProgrammingError

from . import api, search


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeSession:
    def __init__(self, fail_first=False):
        self.fail_first = fail_first
        self.executed = []
        self.rollbacks = 0
        self.closed = False

    def execute(self, statement, params):
        self.executed.append((str(statement), params))
        if self.fail_first and len(self.executed) == 1:
            raise ProgrammingError("documents table missing", params, Exception("undefined table"))
        return FakeResult([SimpleNamespace(
            chunk_id=11, content="A retrieved legacy chunk.", source="guide.pdf", distance=0.2,
            document_id=None, chunk_index=None, page_number=None,
        )])

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


class SemanticSearchTests(unittest.TestCase):
    def test_metadata_query_closes_session_and_keeps_provenance_fields(self):
        session = FakeSession()
        with patch.object(search, "SessionLocal", return_value=session), patch.object(
            search, "generate_embedding", return_value=[0.0] * 384,
        ):
            rows = search.semantic_search("What is in the guide?", top_k=3)
        self.assertTrue(session.closed)
        self.assertEqual(3, session.executed[0][1]["top_k"])
        self.assertIn("LEFT JOIN documents", session.executed[0][0])
        self.assertIsNone(rows[0].page_number)

    def test_old_schema_falls_back_and_rolls_back_failed_statement(self):
        session = FakeSession(fail_first=True)
        with patch.object(search, "SessionLocal", return_value=session), patch.object(
            search, "generate_embedding", return_value=[0.0] * 384,
        ):
            rows = search.semantic_search("What is in the guide?")
        self.assertTrue(session.closed)
        self.assertEqual(1, session.rollbacks)
        self.assertEqual(2, len(session.executed))
        self.assertIn("FROM knowledge_chunks", session.executed[1][0])
        self.assertEqual("guide.pdf", rows[0].source)

    def test_endpoint_keeps_old_fields_and_adds_provenance(self):
        row = SimpleNamespace(
            content="A page excerpt.", source="guide.pdf", distance=0.2,
            chunk_id=11, document_id=3, chunk_index=0, page_number=4,
        )
        client = TestClient(api.app)
        with patch.object(api, "semantic_search", return_value=[row]):
            response = client.post("/semantic-search", json={"query": "Find page evidence", "top_k": 5})
        self.assertEqual(200, response.status_code)
        result = response.json()["results"][0]
        self.assertEqual("guide.pdf", result["source"])
        self.assertEqual(3, result["document_id"])
        self.assertEqual(4, result["page_number"])


if __name__ == "__main__":
    unittest.main()
