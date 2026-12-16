import contextlib
import importlib.util
import io
import runpy
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from google.genai import errors


class BackfillEmbeddingsTests(unittest.TestCase):
    def setUp(self) -> None:
        embedding_service = types.ModuleType("app.services.embedding_service")
        embedding_service.generate_embeddings = Mock()
        client_module = types.ModuleType("app.supabase_client")
        client_module.supabase = Mock()

        script_path = Path(__file__).resolve().parents[1] / "scripts/backfill_embeddings.py"
        spec = importlib.util.spec_from_file_location("_backfill_embeddings_test", script_path)
        assert spec is not None and spec.loader is not None
        self.script = importlib.util.module_from_spec(spec)
        with patch.dict(
            sys.modules,
            {
                embedding_service.__name__: embedding_service,
                client_module.__name__: client_module,
            },
        ):
            spec.loader.exec_module(self.script)

        sleep_patcher = patch.object(self.script.time, "sleep")
        self.sleep = sleep_patcher.start()
        self.addCleanup(sleep_patcher.stop)
        self.generate = embedding_service.generate_embeddings
        self.table = client_module.supabase.schema.return_value.table.return_value
        self.fetch = self.table.select.return_value.is_.return_value.limit.return_value.execute
        self.update_select = self.table.update.return_value.eq.return_value.is_.return_value.select
        self.update = self.update_select.return_value.execute

    def test_empty_results(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.script.main()
        self.assertIn("Total chunks updated: 0", output.getvalue())
        self.generate.assert_not_called()
        self.table.update.assert_not_called()
        self.table.select.assert_called_with("id,content")
        self.table.select.return_value.is_.assert_called_with("embedding", None)
        self.table.select.return_value.is_.return_value.limit.assert_called_with(2)

    def test_multiple_batches_and_embedding_mapping(self) -> None:
        chunks = [{"id": str(i), "content": f"text {i}"} for i in range(5)]
        vectors = [[float(i)] for i in range(5)]
        self.fetch.side_effect = [
            SimpleNamespace(data=chunks[:2]),
            SimpleNamespace(data=chunks[2:4]),
            SimpleNamespace(data=chunks[4:]),
            SimpleNamespace(data=[]),
        ]
        self.generate.side_effect = [vectors[:2], vectors[2:4], vectors[4:]]
        self.update.side_effect = [
            SimpleNamespace(data=[{"id": str(i)}]) for i in range(5)
        ]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.script.main()

        self.assertEqual(
            self.generate.call_args_list,
            [call(["text 0", "text 1"]), call(["text 2", "text 3"]), call(["text 4"])],
        )
        self.assertEqual(
            self.table.update.call_args_list,
            [call({"embedding": vector}) for vector in vectors],
        )
        update_filter = self.table.update.return_value.eq
        self.assertEqual(update_filter.call_args_list, [call("id", str(i)) for i in range(5)])
        self.assertEqual(
            update_filter.return_value.is_.call_args_list,
            [call("embedding", None)] * 5,
        )
        self.assertEqual(self.update_select.call_args_list, [call("id")] * 5)
        self.assertEqual(self.sleep.call_args_list, [call(15), call(15)])
        self.assertIn("Processed batch of 2 chunks", output.getvalue())
        self.assertIn("Processed batch of 1 chunks", output.getvalue())
        self.assertIn("Total chunks updated: 5", output.getvalue())

    def test_rate_limit_retry_succeeds(self) -> None:
        self.fetch.side_effect = [
            SimpleNamespace(data=[{"id": "1", "content": "text"}]),
            SimpleNamespace(data=[]),
        ]
        rate_limit = errors.ClientError(429, {"status": "RESOURCE_EXHAUSTED"})
        self.generate.side_effect = [rate_limit, rate_limit, [[0.1]]]
        self.update.return_value = SimpleNamespace(data=[{"id": "1"}])
        with contextlib.redirect_stdout(io.StringIO()):
            self.script.main()
        self.assertEqual(self.generate.call_count, 3)
        self.assertEqual(self.sleep.call_args_list, [call(15), call(30)])
        self.table.update.assert_called_once_with({"embedding": [0.1]})

    def test_rate_limit_retry_exhaustion(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[{"id": "1", "content": "text"}])
        rate_limit = errors.ClientError(429, {"status": "RESOURCE_EXHAUSTED"})
        self.generate.side_effect = rate_limit
        with self.assertRaises(errors.ClientError) as raised:
            self.script.main()
        self.assertIs(raised.exception, rate_limit)
        self.assertEqual(self.generate.call_count, 5)
        self.assertEqual(self.sleep.call_args_list, [call(15), call(30), call(60), call(120)])
        self.table.update.assert_not_called()

    def test_server_retry_delay_is_used_when_longer(self) -> None:
        self.fetch.side_effect = [
            SimpleNamespace(data=[{"id": "1", "content": "text"}]),
            SimpleNamespace(data=[]),
        ]
        rate_limit = errors.ClientError(
            429,
            {"error": {"status": "RESOURCE_EXHAUSTED", "details": [
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "42.5s"}
            ]}},
        )
        self.generate.side_effect = [rate_limit, [[0.1]]]
        self.update.return_value = SimpleNamespace(data=[{"id": "1"}])
        with contextlib.redirect_stdout(io.StringIO()):
            self.script.main()
        self.sleep.assert_called_once_with(42.5)
        self.table.update.assert_called_once_with({"embedding": [0.1]})

    def test_server_retry_delay_does_not_reduce_backoff(self) -> None:
        rate_limit = errors.ClientError(
            429,
            {"status": "RESOURCE_EXHAUSTED", "details": [
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "3s"}
            ]},
        )
        self.generate.side_effect = [rate_limit, [[0.1]]]
        self.assertEqual(self.script._generate_with_retry(["text"]), [[0.1]])
        self.sleep.assert_called_once_with(15)

    def test_invalid_or_missing_retry_delay_uses_backoff(self) -> None:
        for details in (
            {"status": "RESOURCE_EXHAUSTED"},
            {"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo",
                          "retryDelay": "invalid"}]},
            {"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo",
                          "retryDelay": "-5s"}]},
            {"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo",
                          "retryDelay": "9" * 400 + "s"}]},
        ):
            with self.subTest(details=details):
                self.sleep.reset_mock()
                self.generate.side_effect = [errors.ClientError(429, details), [[0.1]]]
                self.assertEqual(self.script._generate_with_retry(["text"]), [[0.1]])
                self.sleep.assert_called_once_with(15)

    def test_other_gemini_error_is_not_retried(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[{"id": "1", "content": "text"}])
        error = errors.ClientError(400, {"status": "INVALID_ARGUMENT"})
        self.generate.side_effect = error
        with self.assertRaises(errors.ClientError) as raised:
            self.script.main()
        self.assertIs(raised.exception, error)
        self.generate.assert_called_once()
        self.sleep.assert_not_called()
        self.table.update.assert_not_called()

    def test_generation_failure_stops_without_updates(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[{"id": "1", "content": "text"}])
        self.generate.side_effect = RuntimeError("Embedding request failed")
        with self.assertRaisesRegex(RuntimeError, "Embedding request failed"):
            self.script.main()
        self.table.update.assert_not_called()

    def test_mismatched_embedding_count_stops_without_updates(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[{"id": "1", "content": "text"}])
        self.generate.return_value = []
        with self.assertRaisesRegex(ValueError, "Embedding count"):
            self.script.main()
        self.table.update.assert_not_called()

    def test_database_update_failure_stops(self) -> None:
        self.fetch.return_value = SimpleNamespace(
            data=[{"id": "1", "content": "first"}, {"id": "2", "content": "second"}]
        )
        self.generate.return_value = [[0.1], [0.2]]
        self.update.side_effect = RuntimeError("Database update failed")
        with self.assertRaisesRegex(RuntimeError, "Database update failed"):
            self.script.main()
        self.table.update.assert_called_once_with({"embedding": [0.1]})

    def test_unconfirmed_update_stops(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[{"id": "1", "content": "text"}])
        self.generate.return_value = [[0.1]]
        self.update.return_value = SimpleNamespace(data=[])
        with self.assertRaisesRegex(RuntimeError, "update could not be confirmed"):
            self.script.main()
        self.fetch.assert_called_once()

    def test_mismatched_returned_id_stops(self) -> None:
        self.fetch.return_value = SimpleNamespace(data=[{"id": "1", "content": "text"}])
        self.generate.return_value = [[0.1]]
        self.update.return_value = SimpleNamespace(data=[{"id": "other"}])
        with self.assertRaisesRegex(RuntimeError, "update could not be confirmed"):
            self.script.main()
        self.fetch.assert_called_once()

    def test_command_reports_failure_and_exits_nonzero(self) -> None:
        embedding_service = types.ModuleType("app.services.embedding_service")
        embedding_service.generate_embeddings = self.generate
        client_module = types.ModuleType("app.supabase_client")
        client_module.supabase = self.script.supabase
        self.fetch.side_effect = RuntimeError("Database query failed")
        output = io.StringIO()
        with patch.dict(
            sys.modules,
            {
                embedding_service.__name__: embedding_service,
                client_module.__name__: client_module,
            },
        ), contextlib.redirect_stderr(output):
            with self.assertRaises(SystemExit) as raised:
                runpy.run_path(self.script.__file__, run_name="__main__")
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("Backfill failed: Database query failed", output.getvalue())


if __name__ == "__main__":
    unittest.main()
