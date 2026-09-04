"""Values that are the same everywhere, forever. Not config — these are not tunable.

EMBED_DIMENSION exists here and NOWHERE else. Both services/embeddings.py and the
Alembic migration that creates the vector columns import it from this file.

NEVO's 1024-versus-1536 corruption happened precisely because the schema and the
client each carried their own copy of the number. A silently wrong dimension
reaching pgvector corrupts similarity search without ever raising an error.
"""

from __future__ import annotations

# Decision 31. Requested explicitly via cohere.ClientV2(output_dimension=1024).
# embed-v4 allows 256 / 512 / 1024 / 1536; the default is 1536.
EMBED_DIMENSION = 1024

# The search is asymmetric and the direction must not be flipped.
# Challenge = query, institution capability = document.
# Declared gaps = query, partner profile = document.
# Using search_document on both sides produces meaningless numbers that still
# look like scores.
INPUT_TYPE_QUERY = "search_query"
INPUT_TYPE_DOCUMENT = "search_document"
