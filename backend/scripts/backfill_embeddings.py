import math
import re
import sys
import time
from pathlib import Path

from google.genai import errors

backend_dir = str(Path(__file__).resolve().parents[1])
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.services.embedding_service import generate_embeddings
from app.supabase_client import supabase

BATCH_SIZE = 2
REQUEST_DELAY = 15
MAX_ATTEMPTS = 5


def _retry_delay(error: errors.ClientError) -> float:
    details = error.details
    if not isinstance(details, dict):
        return 0.0
    details = details.get("error", details)
    if not isinstance(details, dict):
        return 0.0
    entries = details.get("details", [])
    if not isinstance(entries, list):
        return 0.0

    delays = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if entry.get("@type") != "type.googleapis.com/google.rpc.RetryInfo":
            continue
        duration = entry.get("retryDelay")
        if isinstance(duration, str) and re.fullmatch(r"\d+(?:\.\d+)?s", duration):
            seconds = float(duration[:-1])
            if math.isfinite(seconds):
                delays.append(seconds)
    return max(delays, default=0.0)


def _generate_with_retry(texts: list[str]) -> list[list[float]]:
    for attempt in range(MAX_ATTEMPTS):
        try:
            return generate_embeddings(texts)
        except errors.ClientError as error:
            if error.code != 429 or attempt == MAX_ATTEMPTS - 1:
                raise
            time.sleep(max(REQUEST_DELAY * 2**attempt, _retry_delay(error)))

    raise RuntimeError("Embedding generation attempts exhausted.")


def main() -> None:
    total_updated = 0
    first_batch = True
    while True:
        response = (
            supabase.schema("public")
            .table("document_chunks")
            .select("id,content")
            .is_("embedding", None)
            .limit(BATCH_SIZE)
            .execute()
        )
        if not isinstance(response.data, list):
            raise RuntimeError("Failed to retrieve document chunks.")
        chunks = response.data
        if not chunks:
            break

        if not first_batch:
            time.sleep(REQUEST_DELAY)
        embeddings = _generate_with_retry([chunk["content"] for chunk in chunks])
        first_batch = False
        if len(embeddings) != len(chunks):
            raise ValueError("Embedding count does not match chunk count.")

        for chunk, embedding in zip(chunks, embeddings):
            result = (
                supabase.schema("public")
                .table("document_chunks")
                .update({"embedding": embedding})
                .eq("id", chunk["id"])
                .is_("embedding", None)
                .select("id")
                .execute()
            )
            if (
                not isinstance(result.data, list)
                or len(result.data) != 1
                or not isinstance(result.data[0], dict)
                or result.data[0].get("id") != chunk["id"]
            ):
                raise RuntimeError(
                    "Chunk update could not be confirmed; it may already be embedded."
                )
            total_updated += 1

        print(f"Processed batch of {len(chunks)} chunks; total updated: {total_updated}.")

    print(f"Backfill complete. Total chunks updated: {total_updated}.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Backfill failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
