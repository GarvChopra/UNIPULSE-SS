"""Turning text into a vector. The only file that talks to Cohere.

NO FLASK IMPORT, and that is a rule rather than a preference (architecture Rule 1).
The api key arrives as an argument, so this module can be called from a
calibration script, a seeder or a test without an app and without a request.

DECISION 31 — the client is `cohere.ClientV2`, NOT the v1 `cohere.Client` NEVO
used. v1 has no `output_dimension`, which is the whole reason NEVO migrated its
schema from 1024 up to 1536 instead of simply asking for a shorter vector. v2
takes the parameter, so we ask.

Verified against the installed cohere 5.15.0, not from documentation:
  ClientV2.embed(model, input_type, embedding_types, texts, ..., output_dimension)
  returns EmbedByTypeResponse; the vectors are at  response.embeddings.float_
That unwrapping differs from NEVO's file and had to be written, not copied.
"""

from __future__ import annotations

from typing import Sequence

import cohere

from ..constants import EMBED_DIMENSION, INPUT_TYPE_DOCUMENT, INPUT_TYPE_QUERY

DEFAULT_MODEL = "embed-v4.0"

# Cohere accepts at most 96 texts in one embed call. Step 7 seeds 80 capability
# rows plus partners, so this is crossed in practice, not in theory.
MAX_BATCH = 96


class EmbeddingError(RuntimeError):
    """Something came back that we will not silently accept."""


def embed_query(text: str, api_key: str, model: str = DEFAULT_MODEL) -> list[float]:
    """Embed the thing being MATCHED: a challenge, or a proposal's declared gaps."""
    return _embed([text], INPUT_TYPE_QUERY, api_key, model)[0]


def embed_documents(
    texts: Sequence[str], api_key: str, model: str = DEFAULT_MODEL
) -> list[list[float]]:
    """Embed the things being SEARCHED AGAINST: capability profiles, partner profiles."""
    return _embed(list(texts), INPUT_TYPE_DOCUMENT, api_key, model)


def embed_document(text: str, api_key: str, model: str = DEFAULT_MODEL) -> list[float]:
    return embed_documents([text], api_key, model)[0]


def _embed(
    texts: list[str], input_type: str, api_key: str, model: str
) -> list[list[float]]:
    """THE DIRECTION MATTERS AND MUST NOT BE FLIPPED.

    Cohere embed-v4 puts queries and documents in different subspaces. Embedding
    both sides as `search_document` produces numbers that still look exactly like
    similarity scores, but mean nothing — the worst kind of wrong, because it
    never raises. Two named public functions above exist so the direction is
    visible at every call site instead of being a parameter someone guesses.
    """
    if not api_key:
        raise EmbeddingError("No Cohere API key. Set COHERE_API_KEY in .env.")
    if not texts:
        # Nothing to do is not a failure. The seeder legitimately reaches this
        # when every row already has an embedding.
        return []
    if any(not t or not t.strip() for t in texts):
        raise EmbeddingError("Refusing to embed empty text — the vector would be noise.")

    client = cohere.ClientV2(api_key=api_key)
    vectors: list[list[float]] = []

    for start in range(0, len(texts), MAX_BATCH):
        chunk = texts[start : start + MAX_BATCH]
        # EVERY FAILURE OUT OF THE SDK BECOMES EmbeddingError, HERE, ONCE.
        #
        # None of cohere 5.15.0's thirteen exception classes — TooManyRequests,
        # GatewayTimeout, ServiceUnavailable, Unauthorized and the rest — is a
        # subclass of RuntimeError, so `except EmbeddingError` around a call site
        # catches NONE of them. Checked against the installed package, not
        # assumed.
        #
        # The consequence was not a stack trace, it was DATA LOSS: screen 3
        # creates the report, flushes, then embeds, then commits. An unhandled
        # SDK error propagates, the transaction rolls back, and the citizen's
        # text and photograph are gone — on a rate limit or a slow conference
        # network. That is Q6's "every report is accepted" failing in the demo's
        # own beat-2 path.
        #
        # Wrapped here rather than at each call site because there are three and
        # counting (screen 3, both seeders, calibrate.py), and a call site that
        # forgets is a call site that loses data silently.
        try:
            response = client.embed(
                texts=chunk,
                model=model,
                input_type=input_type,
                embedding_types=["float"],
                output_dimension=EMBED_DIMENSION,
            )
        except EmbeddingError:
            raise
        except Exception as exc:  # noqa: BLE001 - deliberately broad; see above
            # The class name is kept and the message is not, because a Cohere
            # error body can echo the request and this project's own rule is
            # that a failure path never prints a credential.
            raise EmbeddingError(
                f"Cohere did not return embeddings ({type(exc).__name__}). "
                "The caller must carry on without one rather than fail."
            ) from exc

        got = response.embeddings.float_
        if got is None:
            raise EmbeddingError(
                "Cohere returned no float embeddings. Check embedding_types."
            )
        vectors.extend(list(v) for v in got)

    _verify(vectors, len(texts))
    return vectors


def _verify(vectors: list[list[float]], expected_count: int) -> None:
    """Check the shape before it reaches pgvector.

    A wrong dimension does not raise anywhere downstream — pgvector simply
    stores it and similarity search quietly returns nonsense. NEVO's whole
    1024-versus-1536 mess is what this guards against, so it is checked here
    rather than trusted.
    """
    if len(vectors) != expected_count:
        raise EmbeddingError(
            f"Asked for {expected_count} embeddings, got {len(vectors)}."
        )
    for i, v in enumerate(vectors):
        if len(v) != EMBED_DIMENSION:
            raise EmbeddingError(
                f"Embedding {i} has {len(v)} dimensions, expected {EMBED_DIMENSION}. "
                "The column, the client and app/constants.py must all agree."
            )
