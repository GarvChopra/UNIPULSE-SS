"""Surface pass: what departments/schools does each college actually publish?

WHAT THIS IS FOR, and what it deliberately is NOT for.

FOR: completeness. On 2026-09-02 the capability CSV was found to be missing GL
Bajaj's entire Civil Engineering department, and a claim in CLAUDE.md had been
"verified by grep" against that incomplete file. This checks the other three
colleges for the same class of hole, from each institution's own homepage.

NOT FOR: deciding who is competent. A department list answers one question —
"can this college form a supervised team in this discipline?" — and that is the
only question routing should be asking. Decision 5 says routing recommends
rather than allocates; decision 4 says anyone may propose. A college without a
particular lab is not a college whose students cannot solve the problem.

LABS ARE COLLECTED FOR DISPLAY, NOT FOR RANKING. A named lab belongs in the
reason sentence, where a human IIC admin reads it and judges fit for themselves
— "Civil Engineering, with a Fluid Mechanics lab" is more useful to that reader
than "Civil Engineering". It does NOT go into the embedded text. Measured
2026-09-02: pasting GL Bajaj's lab list into its Mechanical row made that row
score LOWER than other colleges' plain Mechanical, because the extra words
diluted the discipline match. The lab list was making the ranking worse while
looking like it should make it better.

Run:  .venv\\Scripts\\python scripts\\surface_pass.py
"""

from __future__ import annotations

import csv
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from collect_glbajaj import fetch  # noqa: E402

EXISTING = ROOT / "demo-data" / "institution-capabilities.csv"
OUT = ROOT / "demo-data" / "surface-pass-department-lists.csv"

SITES = {
    "Galgotias College of Engineering and Technology": "https://galgotiacollege.edu/",
    "Gautam Buddha University": "https://www.gbu.ac.in/",
    "Sharda University": "https://www.sharda.ac.in/",
}

# An anchor is a department/school only if it reads like one. Deliberately
# conservative: a false positive would put a department on a college that does
# not have it, which is the exact failure this script exists to prevent.
LOOKS_LIKE_UNIT = re.compile(
    r"^(Department of |School of |Sharda School of |Institute of )|"
    r"\b(Engineering|Technology|Sciences?|Studies|Management|Law|Pharmacy|"
    r"Nursing|Architecture|Planning|Applications)\b",
    re.I,
)
REJECT = re.compile(
    r"admission|calendar|calender|fee|placement|contact|login|apply|brochure|"
    r"download|notice|circular|alumni|hostel|library|gallery|news|event|"
    r"credit transfer|scholarship|ranking|accreditation|committee|grievance",
    re.I,
)


def units(html: str) -> list[str]:
    found: list[str] = []
    for _, text in re.findall(r'href="([^"]+)"[^>]*>\s*([^<]{4,70}?)\s*<', html):
        name = re.sub(r"\s+", " ", text).strip(" .|>-")
        if not name or REJECT.search(name) or not LOOKS_LIKE_UNIT.search(name):
            continue
        if name.isupper() and len(name) > 8:
            name = name.title()
        if name not in found:
            found.append(name)
    return found


def norm(s: str) -> str:
    s = re.sub(r"\(.*?\)", " ", s.lower())
    s = re.sub(r"\b(department|school|of|and|sharda|the|engineering|studies)\b", " ", s)
    return re.sub(r"[^a-z]", "", s)


def main() -> int:
    existing = list(csv.DictReader(EXISTING.open(encoding="utf-8")))
    rows = []

    for institution, url in SITES.items():
        html, modified = fetch(url)
        if not html:
            print(f"{institution}: could not fetch\n")
            continue

        published = units(html)
        have = {norm(r["name"]) for r in existing if r["institution"] == institution}

        print(f"=== {institution} ===")
        print(f"    {url}   Last-Modified: {modified or 'not sent by the server'}")
        print(f"    {len(published)} units published on the homepage; "
              f"{len(have)} rows already in the CSV")

        missing = [p for p in published if norm(p) and norm(p) not in have]
        if missing:
            print(f"    NOT IN OUR CSV ({len(missing)}) — check each before adding:")
            for m in missing:
                print(f"      - {m}")
        else:
            print("    nothing published that is missing from our CSV")
        print()

        for p in published:
            rows.append({
                "institution": institution,
                "published_name": p,
                "already_in_csv": "yes" if norm(p) in have else "NO",
                "source_url": url,
                "source_last_modified": modified or "server sends no Last-Modified header",
            })

    if rows:
        with OUT.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {len(rows)} rows to {OUT.relative_to(ROOT)}")
        print("\nNOTE: this is a homepage surface pass. A department that a college has "
              "but does not link from its homepage will still be missed — so 'nothing "
              "missing' here means 'nothing missing that they advertise', not 'complete'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
