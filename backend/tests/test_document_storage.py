import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch


class DeleteDocumentTests(unittest.TestCase):
    def test_metadata_failure_after_storage_deletion(self) -> None:
        client = Mock()
        table = client.schema.return_value.table.return_value
        table.select.return_value.eq.return_value.execute.return_value.data = [
            {"storage_path": "document/file.pdf"}
        ]
        database_error = RuntimeError("Database unavailable")
        table.delete.return_value.eq.return_value.execute.side_effect = database_error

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
                service.delete_document("document-id")

        self.assertIs(raised.exception.__cause__, database_error)
        self.assertLess(
            client.mock_calls.index(
                call.storage.from_().remove(["document/file.pdf"])
            ),
            client.mock_calls.index(
                call.schema().table().delete().eq().execute()
            ),
        )


if __name__ == "__main__":
    unittest.main()
