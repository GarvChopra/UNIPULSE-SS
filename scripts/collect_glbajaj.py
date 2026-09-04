"""Collect GL Bajaj department capability detail from the institution's own site.

WHY THIS EXISTS. Build step 6 measured the routing engine against the real data
and found it could not discriminate: 26 of 26 GL Bajaj rows were a bare
department name, median 31 characters, no specialisations at all. A two-word
document cannot be matched against a three-sentence problem statement, and no
threshold fixes that. `demo-data/seed-plan.md` had already flagged it — "faculty
specialisation is not collected, and the PS names it as a routing input". This
closes that gap from the primary source.

WHAT IT TAKES, and why each is legitimate:
  - the department's OWN description of itself (dept_overview, ttype=deptview).
    This is where the real signal is. ECE's own page names "Wireless
    Communication, VLSI Design & Embedded Systems, Antenna Design" — none of
    which appears anywhere in the department's NAME.
  - the department's published laboratory list (ttype=lab), where it exists.

THE DATA STANDARD THIS FOLLOWS (CLAUDE.md, "Collected data is held to a harder
standard than prose"):
  - Primary sources only: glbitm.org, the institution's own site.
  - The source URL is recorded per row, and the server's Last-Modified header
    where it sends one. GL Bajaj's server does not, and the script says so
    rather than substituting the date it was fetched.
  - NOTHING SELF-AUTHORED. Every character in the output came off the page.
    No specialisation is inferred, no abbreviation expanded, no department
    described from general knowledge of what such a department "usually" does.
  - A department that publishes nothing STAYS THIN and is reported as thin.

Run:  .venv\\Scripts\\python scripts\\collect_glbajaj.py
Writes: demo-data/glbajaj-department-detail.csv  (gitignored, like all demo-data)
"""

from __future__ import annotations

import csv
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "demo-data" / "glbajaj-department-detail.csv"

BASE = "https://www.glbitm.org"
OVERVIEW = f"{BASE}/dept_overview.aspx?mpgid=37&pgidtrail=37&sdeptid={{sid}}&ttype=deptview"
DETAIL = f"{BASE}/dept_details.aspx?mpgid=37&pgidtrail=37&sdeptid={{sid}}&ttype={{ttype}}"

# The site's department ids are not contiguous and the listing page does not
# expose all of them, so the range is probed and empty ids are simply skipped.
SDEPTID_RANGE = range(1, 21)

HEADERS = {"User-Agent": "Mozilla/5.0 (UniPulse SIH26043 data collection)"}

# Sentences that describe the institute rather than the department. Excluded so
# a generic paragraph cannot masquerade as capability signal.
BOILERPLATE = re.compile(
    r"^(GL Bajaj Institute of Technology and Management is|The institute is|"
    r"Established in \d{4}, GL Bajaj)", re.I
)


def fetch(url: str) -> tuple[str, str]:
    """Return (html, last_modified). Empty strings on failure — never raises."""
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return (
                response.read().decode("utf-8", errors="replace"),
                response.headers.get("Last-Modified", ""),
            )
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"      fetch failed: {type(exc).__name__}", file=sys.stderr)
        return "", ""


class Text(HTMLParser):
    """Strip tags, keeping text nodes separate. stdlib only — bs4 is not in the stack."""

    def __init__(self):
        super().__init__()
        self.nodes: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.nodes.append(re.sub(r"\s+", " ", data.strip()))


def nodes_of(html: str) -> list[str]:
    parser = Text()
    parser.feed(html)
    return parser.nodes


def description(html: str) -> str:
    """The department's own prose about itself.

    Taken as the longest single text node on the page. Navigation is hundreds of
    short nodes; the description is one long one — so this picks out the real
    content without needing the site's markup to stay the same shape.
    """
    candidates = [
        n for n in nodes_of(html)
        if len(n) > 200 and not BOILERPLATE.match(n)
    ]
    return max(candidates, key=len) if candidates else ""


def name_of(html: str, description_text: str) -> str:
    """The department name, off the page — never guessed.

    Prefers the description's own opening ("The Department of X was
    established..."), because that is the department naming itself.
    """
    match = re.match(
        r"(?:The\s+)?Departments?\s+of\s+([A-Z][A-Za-z&,\-\s]{3,70}?)\s+"
        r"(?:was|is|has|aims|offers|started|came)",
        description_text,
    )
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip(" ,&-")
    title = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if title:
        head = re.sub(r"\s+", " ", title.group(1)).split("|")[0].strip()
        if head and head.lower() not in ("gl bajaj", "laboratories"):
            return head
    return ""


LAB_NOISE = re.compile(r"^(sr\.?\s*no|lab names?|s\.?\s*no\.?|additional facilities)$", re.I)


def labs(html: str) -> list[str]:
    """Lab names from the page's own table. Extraction only."""
    names: list[str] = []
    for cell in re.findall(r"<td[^>]*>(.*?)</td>", html, re.S | re.I):
        value = re.sub(r"<[^>]+>", " ", cell)
        value = re.sub(r"\s+", " ", value).strip(" .|")
        if not value or value.isdigit() or LAB_NOISE.match(value) or len(value) > 90:
            continue
        pretty = value.title()
        if pretty not in names:
            names.append(pretty)
    return names


def main() -> int:
    rows, thin = [], []
    print(f"primary source: {BASE}  (the institution's own site)\n")

    for sid in SDEPTID_RANGE:
        overview_url = OVERVIEW.format(sid=sid)
        html, modified = fetch(overview_url)
        if not html:
            continue

        text = description(html)
        name = name_of(html, text)
        if not name or not text:
            continue

        lab_url = DETAIL.format(sid=sid, ttype="lab")
        lab_html, _ = fetch(lab_url)
        lab_names = labs(lab_html) if lab_html else []
        time.sleep(0.4)                       # a polite guest on someone else's server

        print(f"  [{sid:>2}] {name[:46]:48} {len(text):>5} chars  {len(lab_names):>2} labs")
        if len(text) < 300 and not lab_names:
            thin.append(name)

        rows.append({
            "institution": "GL Bajaj Institute of Technology and Management",
            "sdeptid": sid,
            "department": name,
            "description": text,
            "laboratories": " | ".join(lab_names),
            "description_chars": len(text),
            "lab_count": len(lab_names),
            "source_url": overview_url,
            "lab_source_url": lab_url if lab_names else "",
            "source_last_modified": modified or "server sends no Last-Modified header",
        })

    if not rows:
        print("FAIL  nothing collected. The site's page shape has changed.")
        return 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    median = sorted(r["description_chars"] for r in rows)[len(rows) // 2]
    print(f"\nwrote {len(rows)} rows to {OUT.relative_to(ROOT)}")
    print(f"median description: {median} characters "
          f"(was 31 for the name-only rows that could not be matched)")
    print(f"departments publishing laboratories: "
          f"{sum(1 for r in rows if r['lab_count'])} of {len(rows)}")
    if thin:
        print(f"\nSTILL THIN, left thin rather than filled in ({len(thin)}): "
              f"{', '.join(thin)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
