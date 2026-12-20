import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch


class ListDocumentsTests(unittest.TestCase):
    def test_listing_filters_by_user_id(self) -> None:
        client = Mock()
        records = [{"id": "owned-document"}]
        query = client.schema.return_value.table.return_value.select.return_value
        query.eq.return_value.order.return_value.limit.return_value.execute.return_value.data = records

        fake_client_module = types.ModuleType("app.supabase_client")
        fake_client_module.supabase = client
        service_path = Path(__file__).resolve().parents[1] / "app/services/document_storage.py"
        spec = importlib.util.spec_from_file_location(
            "app.services._document_storage_listing_test", service_path
        )
        assert spec is not None and spec.loader is not None
        service = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"app.supabase_client": fake_client_module}):
            spec.loader.exec_module(service)
            result = service.list_documents("user-123", limit=20)

        self.assertEqual(result, records)
        client.schema.assert_called_once_with("public")
        client.schema.return_value.table.assert_called_once_with("documents")
        query.eq.assert_called_once_with("user_id", "user-123")
        query.eq.return_value.order.assert_called_once_with("created_at", desc=True)
        query.eq.return_value.order.return_value.limit.assert_called_once_with(20)


class DeleteDocumentTests(unittest.TestCase):
    def test_metadata_failure_after_storage_deletion(self) -> None:
        client = Mock()
        table = client.schema.return_value.table.return_value
        table.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = [
            {"storage_path": "document/file.pdf"}
        ]
        database_error = RuntimeError("Database unavailable")
        table.delete.return_value.eq.return_value.eq.return_value.execute.side_effect = database_error

        fake_client_module = types.ModuleType("app.supabase_client")
        fake_client_module.supabase = client
        service_path = Path(__file__).resolve().parents[1] / "app/services/document_storage.py"
        spec = importlib.util.spec_from_file_location(
            "app.services._document_storage_test", service_path
        )
        assert spec is not None and spec.loader is not None
        service = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"app.supabase_client": fake_client_module}):
            spec.loader.exec_module(service)
            with self.assertRaisesRegex(
                RuntimeError,
                "Storage deletion succeeded, but document metadata deletion failed",
            ) as raised:
                service.delete_document("document-id", "user-123")

        self.assertIs(raised.exception.__cause__, database_error)
        self.assertLess(
            client.mock_calls.index(
                call.storage.from_().remove(["document/file.pdf"])
            ),
            client.mock_calls.index(
                call.schema().table().delete().eq().eq().execute()
            ),
        )

    def test_unowned_document_does_not_remove_storage_file(self) -> None:
        client = Mock()
        table = client.schema.return_value.table.return_value
        table.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = []

        fake_client_module = types.ModuleType("app.supabase_client")
        fake_client_module.supabase = client
        service_path = Path(__file__).resolve().parents[1] / "app/services/document_storage.py"
        spec = importlib.util.spec_from_file_location(
            "app.services._document_storage_unowned_test", service_path
        )
        assert spec is not None and spec.loader is not None
        service = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"app.supabase_client": fake_client_module}):
            spec.loader.exec_module(service)
            self.assertFalse(service.delete_document("document-id", "other-user"))

        table.select.return_value.eq.assert_has_calls(
            [call("id", "document-id"), call().eq("user_id", "other-user")]
        )
        client.storage.from_.assert_not_called()
        table.delete.assert_not_called()

    def test_owned_document_deletion_filters_both_queries(self) -> None:
        client = Mock()
        table = client.schema.return_value.table.return_value
        table.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = [
            {"storage_path": "document/file.pdf"}
        ]
        table.delete.return_value.eq.return_value.eq.return_value.execute.return_value = Mock()

        fake_client_module = types.ModuleType("app.supabase_client")
        fake_client_module.supabase = client
        service_path = Path(__file__).resolve().parents[1] / "app/services/document_storage.py"
        spec = importlib.util.spec_from_file_location(
            "app.services._document_storage_owned_test", service_path
        )
        assert spec is not None and spec.loader is not None
        service = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"app.supabase_client": fake_client_module}):
            spec.loader.exec_module(service)
            self.assertTrue(service.delete_document("document-id", "user-123"))

        table.select.return_value.eq.assert_has_calls(
            [call("id", "document-id"), call().eq("user_id", "user-123")]
        )
        table.delete.return_value.eq.assert_has_calls(
            [call("id", "document-id"), call().eq("user_id", "user-123")]
        )
        client.storage.from_().remove.assert_called_once_with(["document/file.pdf"])


class StoreDocumentTests(unittest.TestCase):
    def _mock_store_client(self) -> tuple[Mock, Mock, Mock]:
        client = Mock()
        documents_table = Mock()
        chunks_table = Mock()
        client.schema.return_value.table.side_effect = {
            "documents": documents_table,
            "document_chunks": chunks_table,
        }.__getitem__
        return client, documents_table, chunks_table

    def _load_service(self, client: Mock):
        fake_client_module = types.ModuleType("app.supabase_client")
        fake_client_module.supabase = client
        service_path = Path(__file__).resolve().parents[1] / "app/services/document_storage.py"
        spec = importlib.util.spec_from_file_location(
            "app.services._document_storage_store_test", service_path
        )
        assert spec is not None and spec.loader is not None
        service = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"app.supabase_client": fake_client_module}):
            spec.loader.exec_module(service)
        return service

    def test_storage_path_and_metadata_include_user_id(self) -> None:
        client = Mock()
        service = self._load_service(client)
        user_id = "user-123"
        document_id = "12345678-1234-5678-1234-567812345678"
        with patch.object(service, "uuid4", return_value=document_id):
            result = service.store_document("notes.PDF", b"pdf data", [], user_id)

        expected_path = f"{user_id}/{document_id}.pdf"
        self.assertEqual(result, document_id)
        client.storage.from_.return_value.upload.assert_called_once_with(
            expected_path, b"pdf data"
        )
        metadata = (
            client.schema.return_value.table.return_value.insert.call_args.args[0]
        )
        self.assertEqual(metadata["user_id"], user_id)
        self.assertEqual(metadata["filename"], "notes.PDF")
        self.assertEqual(metadata["storage_path"], expected_path)

    def test_sanitized_filenames_are_stored_without_changing_storage_path(self) -> None:
        cases = [
            ("Normal report 2026.txt", "Normal report 2026.txt", ".txt"),
            ("../../private/report.pdf", "report.pdf", ".pdf"),
            (r"C:\Users\alice\..\report.PDF", "report.PDF", ".pdf"),
            ('report<>:"|?*\x00\x7f\n.txt', "report.txt", ".txt"),
            ("report.PD?F", "report.PDF", ".pdf"),
            ("Résumé 世界 📝.pdf", "Résumé 世界 📝.pdf", ".pdf"),
        ]
        document_id = "12345678-1234-5678-1234-567812345678"
        for filename, expected, extension in cases:
            with self.subTest(filename=filename):
                client = Mock()
                service = self._load_service(client)
                with patch.object(service, "uuid4", return_value=document_id):
                    service.store_document(filename, b"content", [], "user-123")

                metadata = client.schema.return_value.table.return_value.insert.call_args.args[0]
                self.assertEqual(metadata["filename"], expected)
                self.assertEqual(metadata["file_type"], extension.lstrip("."))
                client.storage.from_.return_value.upload.assert_called_once_with(
                    f"user-123/{document_id}{extension}", b"content"
                )

    def test_unsupported_extensions_are_rejected_before_upload(self) -> None:
        for filename in ("program.exe", "document", "report.pdf.exe", "report.pdf."):
            with self.subTest(filename=filename):
                client = Mock()
                service = self._load_service(client)
                with self.assertRaisesRegex(ValueError, "Only PDF and TXT"):
                    service.store_document(filename, b"content", [], "user-123")
                client.storage.from_.assert_not_called()
                client.schema.assert_not_called()

    def test_invalid_filenames_are_rejected_before_upload(self) -> None:
        for filename in ("", " ", ".", "..", ".pdf", ".txt", "<>?.pdf", "../", "dir\\"):
            with self.subTest(filename=filename):
                client = Mock()
                service = self._load_service(client)
                with self.assertRaisesRegex(ValueError, "valid basename"):
                    service.store_document(filename, b"content", [], "user-123")
                client.storage.from_.assert_not_called()
                client.schema.assert_not_called()

    def test_rollback_removes_user_specific_storage_path(self) -> None:
        client = Mock()
        table = client.schema.return_value.table.return_value
        table.insert.return_value.execute.side_effect = RuntimeError("insert failed")
        service = self._load_service(client)
        user_id = "user-123"
        document_id = "12345678-1234-5678-1234-567812345678"
        with patch.object(service, "uuid4", return_value=document_id):
            with self.assertRaisesRegex(RuntimeError, "insert failed"):
                service.store_document("notes.txt", b"text", [], user_id)

        client.storage.from_().remove.assert_called_once_with(
            [f"{user_id}/{document_id}.txt"]
        )

    def test_upload_failure_only_attempts_storage_cleanup(self) -> None:
        client, _, _ = self._mock_store_client()
        client.storage.from_.return_value.upload.side_effect = RuntimeError(
            "upload failed"
        )
        service = self._load_service(client)

        with self.assertRaisesRegex(RuntimeError, "upload failed"):
            service.store_document("notes.txt", b"text", [], "user-123")

        client.schema.assert_not_called()
        client.storage.from_().remove.assert_called_once()

    def test_metadata_failure_cleans_metadata_and_storage_only(self) -> None:
        client, documents_table, chunks_table = self._mock_store_client()
        documents_table.insert.return_value.execute.side_effect = RuntimeError(
            "metadata insert failed"
        )
        service = self._load_service(client)
        chunk = {
            "chunk_index": 0,
            "page_number": None,
            "text": "content",
            "embedding": [0.1],
        }

        with self.assertRaisesRegex(RuntimeError, "metadata insert failed"):
            service.store_document("notes.txt", b"text", [chunk], "user-123")

        documents_table.delete.return_value.eq.return_value.execute.assert_called_once()
        chunks_table.delete.assert_not_called()
        client.storage.from_().remove.assert_called_once()

    def test_chunk_failure_cleans_chunks_metadata_and_storage(self) -> None:
        client, documents_table, chunks_table = self._mock_store_client()
        chunks_table.insert.return_value.execute.side_effect = RuntimeError(
            "chunk insert failed"
        )
        service = self._load_service(client)
        chunk = {
            "chunk_index": 0,
            "page_number": None,
            "text": "content",
            "embedding": [0.1],
        }

        with self.assertRaisesRegex(RuntimeError, "chunk insert failed"):
            service.store_document("notes.txt", b"text", [chunk], "user-123")

        chunks_table.delete.return_value.eq.return_value.execute.assert_called_once()
        documents_table.delete.return_value.eq.return_value.execute.assert_called_once()
        client.storage.from_().remove.assert_called_once()

    def test_cleanup_failure_does_not_stop_remaining_cleanup(self) -> None:
        client, documents_table, chunks_table = self._mock_store_client()
        chunks_table.insert.return_value.execute.side_effect = RuntimeError(
            "chunk insert failed"
        )
        chunks_table.delete.return_value.eq.return_value.execute.side_effect = (
            RuntimeError("chunk cleanup failed")
        )
        service = self._load_service(client)
        chunk = {
            "chunk_index": 0,
            "page_number": None,
            "text": "content",
            "embedding": [0.1],
        }

        with self.assertRaisesRegex(RuntimeError, "rollback was incomplete") as raised:
            service.store_document("notes.txt", b"text", [chunk], "user-123")

        self.assertIn("delete chunks", str(raised.exception))
        self.assertEqual(str(raised.exception.__cause__), "chunk insert failed")
        documents_table.delete.return_value.eq.return_value.execute.assert_called_once()
        client.storage.from_().remove.assert_called_once()


if __name__ == "__main__":
    unittest.main()
