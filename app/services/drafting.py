"""Drafting the challenge statement when a cluster is promoted (PS component 2).

The ONLY LLM call in the platform (decision 25). Groq writes a short statement
from the citizen reports; it is labelled a draft on screen and is editable, and
nothing human blocks it reaching the board.

NO FLASK IMPORT (Rule 1): the api key and model arrive as arguments, so this is
callable from a script or a test. Any failure raises DraftingError and the
caller falls back to a plain assembled statement — a Groq outage must not stop a
pattern becoming a challenge.

THE SYSTEM DOES NOT DIAGNOSE. The prompt asks for a research question, not a
cause. Working out why the wall keeps cracking is the students' work — that is
the point under Smart Education.
"""

from __future__ import annotations

import groq

_SYSTEM = (
    "You turn clusters of citizen reports into short research challenge "
    "statements for university student teams on a government platform. "
    "Write two or three short paragraphs of plain English. State only what the "
    "reports actually say. Do NOT diagnose the cause or name a solution. "
    "Finish with what a student team would need to investigate or design. "
    "No preamble, no headings, no markdown, no bullet points."
)


class DraftingError(RuntimeError):
    """Groq did not return a usable statement. The caller falls back."""


def assembled_statement(report_texts, domain_name: str, place_name: str) -> str:
    """The fallback: a plain statement built from the reports, no LLM.

    Deterministic and clearly a draft. Used when Groq is unreachable, and by the
    seeder, which passes its own hand-authored text instead of calling Groq.
    """
    texts = [t.strip() for t in report_texts if t and t.strip()]
    lead = texts[0] if texts else "a problem"
    return (
        f"Reports from {place_name} describe a recurring {domain_name.lower()} "
        f"problem. {len(texts)} reports have been filed.\n\n"
        f"The first report reads: \"{lead}\"\n\n"
        "A student team would need to establish what is happening, why it "
        "keeps recurring, and what could be done about it."
    )


def draft_challenge_statement(
    report_texts,
    domain_name: str,
    place_name: str,
    *,
    api_key: str,
    model: str,
    timeout: float = 20.0,
) -> str:
    texts = [t.strip() for t in report_texts if t and t.strip()]
    if not texts:
        raise DraftingError("no report text to draft from")
    if not api_key:
        raise DraftingError("no Groq api key")

    joined = "\n\n".join(f"- {t}" for t in texts)
    prompt = (
        f"Domain: {domain_name}\nPlace: {place_name}\n\n"
        f"Citizen reports:\n{joined}\n\n"
        "Write the challenge statement."
    )
    try:
        client = groq.Groq(api_key=api_key, timeout=timeout, max_retries=1)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=450,
        )
        text = (response.choices[0].message.content or "").strip()
    except Exception as exc:  # groq raises several unrelated exception classes
        raise DraftingError(str(exc)) from exc
    if len(text) < 40:
        raise DraftingError("Groq returned too little text")
    return text
