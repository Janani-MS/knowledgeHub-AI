import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.testclient import TestClient


class DeleteDocumentRouteTests(unittest.TestCase):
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
        processor = types.ModuleType("app.services.document_processor")
        processor.process_document = Mock()
        storage = types.ModuleType("app.services.document_storage")
        storage.delete_document = Mock()
        storage.list_documents = Mock()
        storage.store_document = Mock()
        embedding = types.ModuleType("app.services.embedding_service")
        embedding.generate_embeddings = Mock()

        route_path = Path(__file__).resolve().parents[1] / "app/routes/documents.py"
        spec = importlib.util.spec_from_file_location(
            "app.routes._documents_test", route_path
        )
        assert spec is not None and spec.loader is not None
        self.routes = importlib.util.module_from_spec(spec)
        with patch.dict(
            sys.modules,
            {
                auth.__name__: auth,
                processor.__name__: processor,
                storage.__name__: storage,
                embedding.__name__: embedding,
            },
        ):
            spec.loader.exec_module(self.routes)
        app = FastAPI()
        app.include_router(self.routes.router)
        self.client = TestClient(app)
        self.delete_document = storage.delete_document
        self.list_documents = storage.list_documents
        self.store_document = storage.store_document
        self.process_document = processor.process_document
        self.generate_embeddings = embedding.generate_embeddings
        self.document_id = str(uuid4())

    def test_listing_passes_authenticated_user_id_to_service(self) -> None:
        records = [{"id": "owned-document"}]
        self.list_documents.return_value = records
        response = self.client.get(
            "/documents", headers={"Authorization": "Bearer test-token"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"documents": records})
        self.list_documents.assert_called_once_with("authenticated-user-id", 50)

    def test_listing_requires_authentication(self) -> None:
        response = self.client.get("/documents")
        self.assertEqual(response.status_code, 401)
        self.list_documents.assert_not_called()

    def test_successful_deletion(self) -> None:
        self.delete_document.return_value = True
        response = self.client.delete(
            f"/documents/{self.document_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "Document deleted successfully."})
        self.delete_document.assert_called_once_with(
            self.document_id, "authenticated-user-id"
        )

    def test_invalid_uuid(self) -> None:
        response = self.client.delete(
            "/documents/not-a-uuid",
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 422)
        self.delete_document.assert_not_called()

    def test_missing_document(self) -> None:
        self.delete_document.return_value = False
        response = self.client.delete(
            f"/documents/{self.document_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Document not found."})

    def test_unowned_document_returns_404(self) -> None:
        self.delete_document.return_value = False
        response = self.client.delete(
            f"/documents/{self.document_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Document not found."})
        self.delete_document.assert_called_once_with(
            self.document_id, "authenticated-user-id"
        )

    def test_deletion_requires_authentication(self) -> None:
        response = self.client.delete(f"/documents/{self.document_id}")
        self.assertEqual(response.status_code, 401)
        self.delete_document.assert_not_called()

    def test_upload_requires_authentication(self) -> None:
        response = self.client.post(
            "/documents/upload",
            files={"file": ("notes.txt", b"document text", "text/plain")},
        )
        self.assertEqual(response.status_code, 401)
        self.process_document.assert_not_called()
        self.store_document.assert_not_called()

    def test_upload_passes_authenticated_user_id_to_storage(self) -> None:
        chunks = [
            {
                "document_name": "notes.txt",
                "page_number": None,
                "chunk_index": 0,
                "text": "document text",
            }
        ]
        self.process_document.return_value = chunks
        self.generate_embeddings.return_value = [[0.1, 0.2]]
        self.store_document.return_value = "document-id"

        response = self.client.post(
            "/documents/upload",
            files={"file": ("notes.txt", b"document text", "text/plain")},
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["document_id"], "document-id")
        self.store_document.assert_called_once_with(
            "notes.txt",
            b"document text",
            [{**chunks[0], "embedding": [0.1, 0.2]}],
            "authenticated-user-id",
        )

    def test_service_failure(self) -> None:
        self.delete_document.side_effect = RuntimeError("sensitive internal details")
        with patch.object(self.routes.logger, "exception") as log:
            response = self.client.delete(
                f"/documents/{self.document_id}",
                headers={"Authorization": "Bearer test-token"},
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Failed to delete document."})
        self.assertNotIn("sensitive internal details", response.text)
        log.assert_called_once()
        self.delete_document.assert_called_once_with(
            self.document_id, "authenticated-user-id"
        )


if __name__ == "__main__":
    unittest.main()
