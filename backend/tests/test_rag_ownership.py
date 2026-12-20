import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.testclient import TestClient


BACKEND_DIR = Path(__file__).resolve().parents[1]


def load_module(module_name: str, path: Path, stubs: dict[str, types.ModuleType]):
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    return module


class ChatOwnershipTests(unittest.TestCase):
    def setUp(self) -> None:
        auth = types.ModuleType("app.auth")
        bearer = HTTPBearer(auto_error=False)

        def get_current_user_id(
            credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
        ) -> str:
            if credentials is None:
                raise HTTPException(status_code=401, detail="Not authenticated.")
            return "authenticated-user-id"

        auth.get_current_user_id = get_current_user_id
        rag = types.ModuleType("app.services.rag_service")
        rag.answer_question = Mock(return_value={"answer": "answer", "sources": []})
        chat_path = BACKEND_DIR / "app/routes/chat.py"
        self.chat = load_module(
            "app.routes._chat_ownership_test",
            chat_path,
            {"app.auth": auth, "app.services.rag_service": rag},
        )
        self.answer_question = rag.answer_question
        app = FastAPI()
        app.include_router(self.chat.router)
        self.client = TestClient(app)

    def test_ask_requires_authentication(self) -> None:
        response = self.client.post("/ask", json={"question": "A question?"})
        self.assertEqual(response.status_code, 401)
        self.answer_question.assert_not_called()

    def test_authenticated_user_id_is_forwarded(self) -> None:
        document_id = str(uuid4())
        response = self.client.post(
            "/ask",
            json={
                "question": "A question?",
                "match_count": 4,
                "document_id": document_id,
                "user_id": "untrusted-body-user-id",
            },
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"answer": "answer", "sources": []})
        self.answer_question.assert_called_once_with(
            "A question?",
            user_id="authenticated-user-id",
            match_count=4,
            document_id=document_id,
        )

    def test_blank_and_overlong_questions_return_400(self) -> None:
        for question in ("", " \t\n", "q" * 2001):
            with self.subTest(question_length=len(question)):
                response = self.client.post(
                    "/ask",
                    json={"question": question},
                    headers={"Authorization": "Bearer test-token"},
                )
                self.assertEqual(response.status_code, 400)
        self.answer_question.assert_not_called()

    def test_invalid_match_count_returns_400(self) -> None:
        for match_count in (0, 11, "5", 1.5, True):
            with self.subTest(match_count=match_count):
                response = self.client.post(
                    "/ask",
                    json={"question": "A question?", "match_count": match_count},
                    headers={"Authorization": "Bearer test-token"},
                )
                self.assertEqual(response.status_code, 400)
        self.answer_question.assert_not_called()

    def test_invalid_document_id_returns_400(self) -> None:
        response = self.client.post(
            "/ask",
            json={"question": "A question?", "document_id": "not-a-uuid"},
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 400)
        self.answer_question.assert_not_called()

    def test_service_failure_returns_sanitized_500(self) -> None:
        self.answer_question.side_effect = RuntimeError(
            "sensitive internal details"
        )
        response = self.client.post(
            "/ask",
            json={"question": "A question?"},
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.json(), {"detail": "Failed to answer question."}
        )
        self.assertNotIn("sensitive internal details", response.text)


class RagOwnershipTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document_id = str(uuid4())
        answer = types.ModuleType("app.services.answer_service")
        answer.generate_answer = Mock(return_value="grounded answer")
        embedding = types.ModuleType("app.services.embedding_service")
        embedding.generate_embedding = Mock(return_value=[0.1] * 1536)
        search = types.ModuleType("app.services.search_service")
        search.search_similar_chunks = Mock(
            return_value=[
                {
                    "document_id": self.document_id,
                    "filename": "notes.txt",
                    "chunk_index": 0,
                    "page_number": None,
                    "similarity": 0.9,
                    "content": "Relevant content",
                }
            ]
        )
        self.rag = load_module(
            "app.services._rag_ownership_test",
            BACKEND_DIR / "app/services/rag_service.py",
            {
                answer.__name__: answer,
                embedding.__name__: embedding,
                search.__name__: search,
            },
        )
        self.generate_embedding = embedding.generate_embedding
        self.search_similar_chunks = search.search_similar_chunks
        self.generate_answer = answer.generate_answer

    def test_rag_forwards_user_id_and_preserves_sources(self) -> None:
        result = self.rag.answer_question(
            "A question?", "user-123", match_count=3, document_id=self.document_id
        )
        self.generate_embedding.assert_called_once_with("A question?")
        self.search_similar_chunks.assert_called_once_with(
            [0.1] * 1536,
            user_id="user-123",
            match_count=3,
            document_id=self.document_id,
        )
        self.generate_answer.assert_called_once()
        self.assertEqual(result["answer"], "grounded answer")
        self.assertEqual(result["sources"][0]["document_id"], self.document_id)

    def test_no_results_skips_answer_generation(self) -> None:
        self.search_similar_chunks.return_value = []
        result = self.rag.answer_question("A question?", "user-123")
        self.assertEqual(
            result,
            {
                "answer": "No relevant document information was found.",
                "sources": [],
            },
        )
        self.generate_answer.assert_not_called()

    def test_invalid_question_and_match_count_are_rejected(self) -> None:
        for question, match_count in (("", 5), (" \n", 5), ("Question?", 0), ("Question?", True)):
            with self.subTest(question=question, match_count=match_count):
                with self.assertRaises(ValueError):
                    self.rag.answer_question(question, "user-123", match_count)
        self.generate_embedding.assert_not_called()
        self.search_similar_chunks.assert_not_called()

    def test_invalid_user_ids_are_rejected_before_services(self) -> None:
        for user_id in ("", " \t\n", None, 123):
            with self.subTest(user_id=user_id):
                with self.assertRaises(ValueError):
                    self.rag.answer_question("A question?", user_id)
        self.generate_embedding.assert_not_called()
        self.search_similar_chunks.assert_not_called()

    def test_invalid_document_ids_are_rejected_before_services(self) -> None:
        for document_id in ("not-a-uuid", "", 123):
            with self.subTest(document_id=document_id):
                with self.assertRaises(ValueError):
                    self.rag.answer_question(
                        "A question?", "user-123", document_id=document_id
                    )
        self.generate_embedding.assert_not_called()
        self.search_similar_chunks.assert_not_called()


class SearchOwnershipTests(unittest.TestCase):
    def test_rpc_receives_user_and_document_filters(self) -> None:
        client_module = types.ModuleType("app.supabase_client")
        client = Mock()
        client_module.supabase = client
        search = load_module(
            "app.services._search_ownership_test",
            BACKEND_DIR / "app/services/search_service.py",
            {"app.supabase_client": client_module},
        )
        rows = [{"document_id": "doc-1", "content": "match"}]
        client.rpc.return_value.execute.return_value = SimpleNamespace(data=rows)

        result = search.search_similar_chunks(
            [0.1] * 1536,
            user_id="user-123",
            match_count=4,
            document_id="doc-1",
        )

        self.assertEqual(result, rows)
        client.rpc.assert_called_once_with(
            "match_document_chunks",
            {
                "query_embedding": [0.1] * 1536,
                "filter_user_id": "user-123",
                "match_count": 4,
                "filter_document_id": "doc-1",
            },
        )

    def test_empty_rpc_result_remains_empty(self) -> None:
        client_module = types.ModuleType("app.supabase_client")
        client = Mock()
        client_module.supabase = client
        search = load_module(
            "app.services._search_ownership_empty_test",
            BACKEND_DIR / "app/services/search_service.py",
            {"app.supabase_client": client_module},
        )
        client.rpc.return_value.execute.return_value = SimpleNamespace(data=[])

        self.assertEqual(
            search.search_similar_chunks([0.1] * 1536, user_id="user-123"), []
        )
        client.rpc.assert_called_once()


if __name__ == "__main__":
    unittest.main()
