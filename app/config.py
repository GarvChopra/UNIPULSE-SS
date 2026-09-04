"""Configuration: environment values, plus the tunable numbers.

Two rules govern this file.

1. Secrets come from the environment, never from source. `.env` is gitignored.
2. The tunable numbers live here and the screen that depends on one displays its
   value, so a judge reads it as policy rather than as magic. Numbers that have
   no agreed value are None. **None means ask — never invent a default.**

`.env` is read by the stdlib loader below, not by python-dotenv, which is not in
the stack table. One consequence: `flask run` only auto-loads `.env` when
python-dotenv is installed, so this file does the loading itself.
"""

from __future__ import annotations

import os
import pathlib
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"


def load_env(path: pathlib.Path = ENV_FILE) -> dict[str, str]:
    """Minimal KEY=VALUE reader. Ignores blanks and # comments. Missing file → {}."""
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


_env = load_env()


def env(key: str, default: str = "") -> str:
    """A real environment variable wins; `.env` is the local fallback.

    This order is not cosmetic. On Render there is NO `.env` file — it is
    gitignored and never deployed — and secrets arrive as environment
    variables. Reading only `.env` means every value is empty in production,
    Config.check() raises, and gunicorn never boots.
    """
    return os.environ.get(key) or _env.get(key, default)


def is_pooled(url: str) -> bool:
    """True if this is Neon's PgBouncer endpoint. Tests the HOSTNAME only.

    Testing the whole URL would match a password or database name that happens
    to contain "-pooler", passing a direct endpoint off as pooled.
    """
    return "-pooler" in (urlsplit(url).hostname or "")


def _check_not_inverted(label: str, high: float | None, medium: float | None) -> None:
    if high is not None and medium is not None and high < medium:
        raise RuntimeError(
            f"{label} cut-offs are inverted: high={high} is below medium={medium}."
        )


class Config:
    # ── Secrets and connections ──────────────────────────────────────────────
    SECRET_KEY = env("SECRET_KEY")

    # The POOLED endpoint (host contains "-pooler"). The app only.
    SQLALCHEMY_DATABASE_URI = env("DATABASE_URL")

    # The DIRECT endpoint. Alembic only — transaction-mode pooling leaks session
    # state between clients, which corrupts migrations.
    DIRECT_URL = env("DIRECT_URL")

    COHERE_API_KEY = env("COHERE_API_KEY")
    GROQ_API_KEY = env("GROQ_API_KEY")

    # ── Neon survives being asleep only because of these (decision 32) ───────
    # Neon free-tier computes suspend after 5 minutes idle and scale-to-zero
    # cannot be disabled. Under gunicorn every worker holds its own pool, so
    # after a suspend every pooled connection in every worker is dead and the
    # next request returns a 500 that reads like an application bug.
    #
    #   pool_pre_ping  tests liveness before handing a connection out and
    #                  silently replaces dead ones. THE fix for stale-pool 500s.
    #   pool_recycle   240s, under Neon's 300s suspend window, so connections
    #                  retire before Neon kills them.
    #   connect_timeout generous, so the first call after a wake waits instead
    #                  of failing.
    #
    # These turn a hard error into a reconnect and a short pause. They cannot
    # remove the pause; nothing on the free plan can.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 240,
        "connect_args": {"connect_timeout": 30},
    }

    # ── The map (screens 3 and 4) ────────────────────────────────────────────
    # Leaflet is VENDORED in app/static/vendor/leaflet (1.9.4, MIT), so the map
    # code never fetches from a CDN at demo time. Only the tiles come over the
    # network, and that is true of every provider.
    #
    # THE KEY IS NOT A SECRET IN THE USUAL SENSE - a tile key is readable in the
    # page source by design - but it is still an account credential, so it comes
    # from the environment like everything else and never from source.
    # Lock it to your domain in the MapTiler dashboard once this is on Render;
    # that, not hiding it, is what stops someone else spending your allowance.
    #
    # EMPTY IS A SUPPORTED STATE, NOT A BROKEN ONE. With no key the map falls
    # back to OpenStreetMap's own tiles, which need no account. The screen says
    # which source it is using rather than looking identical either way.
    MAPTILER_KEY = env("MAPTILER_KEY", "").strip()

    # ── Evidence uploads (screen 3) ──────────────────────────────────────────
    # Photographs, videos and documents attached to a report. Under static/ so
    # Flask serves them with no extra route; the whole directory is gitignored
    # except .gitkeep, so a fresh clone has somewhere to write.
    #
    # MAX_CONTENT_LENGTH is a TRUST BOUNDARY, not a preference. Without it a
    # single request can spool an unbounded body to disk on a free Render
    # instance. 16MB takes a phone photograph and a short video comfortably;
    # Werkzeug rejects anything larger before it reaches a route.
    UPLOAD_FOLDER = str(ROOT / "app" / "static" / "uploads")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    # Checked against the ACTUAL extension of the uploaded filename, never
    # against the browser-supplied content type, which the client chooses.
    ALLOWED_UPLOAD_EXTENSIONS = frozenset(
        {
            "jpg", "jpeg", "png", "webp", "heic",       # photo
            "mp4", "mov", "webm",                        # video
            "pdf", "doc", "docx", "txt",                 # document
            "m4a", "mp3", "ogg", "wav",                  # audio
        }
    )

    # ── Deployment ────────────────────────────────────
    # True ONLY where a trusted proxy terminates TLS in front of the app - that
    # is Render, and nowhere else. It must stay false locally: ProxyFix trusts
    # X-Forwarded-Proto from whoever connects, so with it on, any client can
    # claim https over plain http, the session cookie gets Secure, the browser
    # discards it, and sign-in fails silently. That is the same failure that
    # tying `secure` to app.debug caused, reached through a header instead.
    BEHIND_PROXY = env("BEHIND_PROXY", "false").strip().lower() in ("1", "true", "yes")

    # ── AI models ────────────────────────────────────────────────────────────
    # A knob, not a secret, so it lives here and not in .env.
    # Groq drafts the challenge statement and nothing else (decision 25).
    # Qwen chosen for multilingual strength: reports arrive in Hindi and
    # Hinglish and the drafted statement must read cleanly in English.
    # Fallback if drafts come out thin: llama-3.3-70b-versatile.
    GROQ_MODEL = "qwen/qwen3.8-27b"
    COHERE_EMBED_MODEL = "embed-v4.0"

    # ── The tunable numbers (architecture doc §6) ────────────────────────────
    # Shown on the screen that depends on them. None = no agreed value yet.

    # How many suggestions to show a college at the top of its queue. DISPLAY
    # ONLY — decision 46 removed the first-refusal window, so this never decides
    # who can SEE a challenge. Everyone sees everything.
    #
    # CAREFUL AT STEP 9: rank(limit=...) slices unconditionally, and seeded
    # challenge 3 is a deliberate FOUR-way tie. Passing this limit to the
    # "Suggested for you" tab would render three of the four and quietly destroy
    # the beat that tie exists to create. That tab should pass NO limit.
    MAX_CANDIDATES = 3

    # Days with no acceptance before a challenge is surfaced as `unclaimed` on
    # the government dashboard, for an officer to invite an institution directly.
    # Two weeks: long enough to read as a fair chance, short enough that a
    # challenge nobody wants does not sit on the board unnoticed.
    UNCLAIMED_AFTER_DAYS = 14

    # How many reports in one cluster before a pattern is raised into a
    # challenge. Set to 6 so the demo's SIXTH report — the one submitted live —
    # is what fires promotion. At 5 it would have fired before the demo began,
    # and beat 4 would be a screen to point at rather than something that happens.
    PROMOTION_MIN_REPORTS = 6

    # The period those reports must fall within. The seeded reports span six
    # weeks, so 90 days has room, and it is long enough for a monsoon-cycle
    # recurrence to still count as the same pattern.
    PROMOTION_WINDOW_DAYS = 90

    # The geographic unit density is counted in. "block" exists in BOTH region
    # trees — Jharkhand's and Greater Noida's — so the Jharkhand swap stays a
    # configuration change.
    PROMOTION_REGION_LEVEL = "block"

    # MEASURED 2026-09-02 against our own seeded rows — build step 8.
    # Reproduce with: .venv/Scripts/python scripts/calibrate.py
    #
    # Across the three seeded challenges, the institutions that genuinely have a
    # fitting discipline scored 0.2822 to 0.4181; everyone else scored 0.1001 to
    # 0.2475. The two groups do not overlap, and HIGH sits inside that 0.0347
    # gap. MEDIUM is the median of the non-fitting scores.
    #
    # These are much lower than NEVO's 0.88 / 0.72 and that is expected, not a
    # weakness: cosine similarity between a short problem statement and a
    # discipline description does not reach 0.9. NEVO's numbers cite a document
    # absent from that repo and were calibrated on Delhi civic text at a
    # different vector width — inheriting them would have been a confident
    # number with nothing behind it.
    #
    # Because the raw figure reads low to someone expecting a percentage, the
    # SCREEN SHOWS THE BAND WORD AND THE REASON SENTENCE, never the bare number.
    MATCH_HIGH_THRESHOLD = 0.26
    MATCH_MEDIUM_THRESHOLD = 0.201

    # THE SECOND CONSUMER'S CUT-OFFS — NOT CALIBRATED. None means ask, same as
    # every other tunable above before step 8 measured it. NEVO's 0.88/0.72
    # mistake was inheriting a number calibrated on someone else's text; reusing
    # MATCH_HIGH_THRESHOLD here would be the identical mistake against a
    # different domain (declared gaps vs partner profiles, not challenge
    # statements vs institution capability text). Until there is seeded
    # gap<->partner data to run scripts/calibrate.py against, rank() correctly
    # returns BAND_UNCALIBRATED for every match and the screen says so.
    GAPS_HIGH_THRESHOLD = None
    GAPS_MEDIUM_THRESHOLD = None

    # ── The six credibility inputs and what each is worth (decision 50) ──────
    # CHOSEN BY THE USER 2026-09-03 from three costed options, against the rule
    # this file already states in words: "a lone, well-evidenced report from a
    # PRI/ULB submitter can outrank forty thin anonymous ones."
    #
    # On these weights that reads 0.617 against 0.417 — and 0.417 is the HARSH
    # case, where all forty corroborated each other too. Margin 0.200.
    #
    # A CLUSTER-LED WEIGHTING IS IMPOSSIBLE, not merely disfavoured: at
    # cluster 0.30 / community 0.20 the lone report scores 0.412 against 0.647
    # and the stated rule INVERTS. Do not propose "let the numbers lead" without
    # also proposing to change that rule.
    #
    # Shown on the home page like every other tunable, so a judge reads them as
    # policy rather than as magic.
    CREDIBILITY_WEIGHTS = {
        "cluster_size": 0.15,
        "submitter_channel": 0.25,
        "evidence": 0.25,
        "community": 0.10,
        "officer": 0.20,
        "ai_content_check": 0.05,
    }

    # How much each kind of account is trusted to have seen what it reports.
    # A ward office filing on behalf of a street is not the same as a fresh
    # account, and decision 35 is explicit that "anonymous" here means a
    # low-trust CITIZEN account, never the absence of one.
    SUBMITTER_WEIGHTS = {
        "citizen": 0.25,
        "pri": 0.75,
        "ulb": 0.75,
        "department": 1.0,
    }

    # Where a count stops adding. Reaching the promotion threshold is what "as
    # many reports as this pattern needs" means, so the cluster scale is tied to
    # PROMOTION_MIN_REPORTS rather than to a number of its own.
    EVIDENCE_FOR_FULL_MARK = 3
    CONFIRMATIONS_FOR_FULL_MARK = 3

    # ── Validation ───────────────────────────────────────────────────────────
    REQUIRED = ("SECRET_KEY", "SQLALCHEMY_DATABASE_URI", "DIRECT_URL")

    @classmethod
    def check(cls) -> None:
        """Fail loudly at startup rather than silently at the first query."""
        missing = [name for name in cls.REQUIRED if not getattr(cls, name)]
        if missing:
            raise RuntimeError(
                f"Missing in {ENV_FILE}: {', '.join(missing)}. "
                "Copy .env.example to .env and fill it in."
            )
        if not is_pooled(cls.SQLALCHEMY_DATABASE_URI):
            raise RuntimeError(
                "DATABASE_URL is not the pooled Neon endpoint (no '-pooler' in the host). "
                "The app uses pooled; Alembic uses direct."
            )
        # band_for() raises on an inverted pair, but only at render time inside
        # rank() — i.e. on the board screen, one of the three demo peaks. One
        # check here moves that failure to startup, for both consumers.
        _check_not_inverted("Match", cls.MATCH_HIGH_THRESHOLD, cls.MATCH_MEDIUM_THRESHOLD)
        _check_not_inverted("Gap-match", cls.GAPS_HIGH_THRESHOLD, cls.GAPS_MEDIUM_THRESHOLD)
        if is_pooled(cls.DIRECT_URL):
            raise RuntimeError(
                "DIRECT_URL is pooled. Alembic must bypass the pooler — "
                "transaction-mode pooling leaks session state and corrupts migrations."
            )
