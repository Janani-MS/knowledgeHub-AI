import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient


class DeleteDocumentRouteTests(unittest.TestCase):
    def setUp(self) -> None:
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
        self.document_id = str(uuid4())

    def test_successful_deletion(self) -> None:
        self.delete_document.return_value = True
        response = self.client.delete(f"/documents/{self.document_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "Document deleted successfully."})
        self.delete_document.assert_called_once_with(self.document_id)

    def test_invalid_uuid(self) -> None:
        response = self.client.delete("/documents/not-a-uuid")
        self.assertEqual(response.status_code, 422)
        self.delete_document.assert_not_called()

    def test_missing_document(self) -> None:
        self.delete_document.return_value = False
        response = self.client.delete(f"/documents/{self.document_id}")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Document not found."})

    def test_service_failure(self) -> None:
        self.delete_document.side_effect = RuntimeError("sensitive internal details")
        with patch.object(self.routes.logger, "exception") as log:
            response = self.client.delete(f"/documents/{self.document_id}")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Failed to delete document."})
        self.assertNotIn("sensitive internal details", response.text)
        log.assert_called_once()


if __name__ == "__main__":
    unittest.main()
