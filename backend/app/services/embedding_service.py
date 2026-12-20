import math

from google import genai
from google.genai import errors
from google.genai import types

from ..config import GEMINI_API_KEY


def generate_embedding(text: str) -> list[float]:
    return generate_embeddings([text])[0]


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    if not texts:
        raise ValueError("At least one text is required.")
    if any(not text.strip() for text in texts):
        raise ValueError("Texts must not be empty or whitespace-only.")

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        try:
            response = client.models.embed_content(
                model="gemini-embedding-001",
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=1536),
            )
        finally:
            client.close()
    except errors.ClientError as error:
        if error.code == 429:
            raise
        raise RuntimeError(
            "Embedding generation failed. Please try again."
        ) from None
    except Exception:
        raise RuntimeError("Embedding generation failed. Please try again.") from None

    embeddings = getattr(response, "embeddings", None)
    if not isinstance(embeddings, (list, tuple)) or len(embeddings) != len(texts):
        raise ValueError(
            "The embedding API response must contain one embedding per input text."
        )

    results: list[list[float]] = []
    for embedding in embeddings:
        values = getattr(embedding, "values", None)
        if not isinstance(values, (list, tuple)) or len(values) != 1536:
            raise ValueError(
                "Each embedding must contain exactly 1536 dimensions."
            )
        try:
            vector = [float(value) for value in values]
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("The embedding API returned invalid values.") from error
        if not all(math.isfinite(value) for value in vector):
            raise ValueError("The embedding API returned non-finite values.")
        results.append(vector)

    return results
