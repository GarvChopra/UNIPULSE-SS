"""Build step 8 — measure the match cut-offs against OUR OWN seeded rows.

WHY THIS SCRIPT EXISTS RATHER THAN A CONSTANT. NEVO's 0.88 / 0.72 cite a
"Progress Log §5.2.3" that does not exist in that repository, were calibrated on
Delhi civic-complaint text, and sit in a distribution that a different vector
width shifts. Inheriting them would be exactly the "confident number with
nothing behind it" the integrity rule forbids.

WHAT IT MEASURES. The three seeded challenges are run against every embedded
capability row in Neon. For each challenge we already know, from the data, which
institutions genuinely have a fitting discipline. The cut-offs are then placed
where they separate those from the rest — and the script PRINTS the gap it is
placing them in, so the choice is checkable rather than asserted.

Run:  .venv\\Scripts\\python scripts\\calibrate.py
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.config import Config  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.accounts import Institution, InstitutionCapability  # noqa: E402
from app.services.embeddings import embed_query  # noqa: E402
from app.services.matching import Candidate, rank  # noqa: E402

CHALLENGES = {
    "health screening follow-up": (
        "People screened at a community health camp are not returning for treatment. "
        "We need to trace patients after screening, understand why they drop out, and "
        "design a follow-up and reminder process that community health workers can run.",
        # Only Sharda has medicine, nursing, allied health or pharmacy.
        {"Sharda University"},
    ),
    "flood early warning and evacuation": (
        "A low-lying settlement floods every monsoon and families are evacuated late. "
        "We need hazard and vulnerability mapping of the settlement, an early warning "
        "arrangement, evacuation routing, and a preparedness plan the local body can adopt.",
        # Only GBU has a disaster management institute.
        {"Gautam Buddha University"},
    ),
    "structural safety of a school building": (
        "Cracks have appeared in a government school building and parents are frightened "
        "to send their children. We need a structural assessment of the building, testing "
        "of the concrete and the foundation, and a repair or rebuild recommendation.",
        # ALL FOUR have Civil Engineering. This is the tie, and it is correct.
        {"GL Bajaj Institute of Technology and Management",
         "Galgotias College of Engineering and Technology",
         "Gautam Buddha University",
         "Sharda University"},
    ),
}


def main() -> int:
    app = create_app()
    with app.app_context():
        names = {i.id: i.name for i in db.session.query(Institution).all()}
        rows = (
            db.session.query(InstitutionCapability)
            .filter(InstitutionCapability.embedding.isnot(None))
            .all()
        )
        candidates = [
            Candidate(id=c.id, group_id=c.institution_id, label=c.name,
                      level=c.level, detail="", embedding=list(c.embedding))
            for c in rows
        ]
        print(f"{len(candidates)} embedded capability rows, {len(names)} institutions\n")

        # Every expected name must resolve to a seeded institution. Otherwise a
        # rename in the CSV silently moves institutions into the wrong bucket and
        # the script prints a threshold framed as a measurement. Run before
        # seeding and this fires instead of a bare min() ValueError.
        seeded = set(names.values())
        for title, (_, expected) in CHALLENGES.items():
            missing = expected - seeded
            if missing:
                print(f"FAIL  {title}: expected institution(s) not seeded: {sorted(missing)}")
                print("      Seed first, or fix the names in CHALLENGES to match the CSV.")
                return 1

        fitting: list[float] = []      # institutions that genuinely have the discipline
        others: list[float] = []       # everyone else

        for title, (text, expected) in CHALLENGES.items():
            matches = rank(embed_query(text, Config.COHERE_API_KEY), candidates)
            print(f"{title}")
            for m in matches:
                who = names[m.group_id]
                bucket = "FITS" if who in expected else "    "
                (fitting if who in expected else others).append(m.score)
                print(f"   {bucket}  {m.score:.4f}  {who[:38]:40} via {m.matched_label[:30]}")
            print()

        low_fitting = min(fitting)
        high_other = max(others)
        print("=" * 74)
        print(f"institutions that genuinely fit : {len(fitting)} scores, "
              f"lowest {low_fitting:.4f}, highest {max(fitting):.4f}")
        print(f"everyone else                   : {len(others)} scores, "
              f"lowest {min(others):.4f}, highest {high_other:.4f}")

        if low_fitting <= high_other:
            print("\nTHE TWO GROUPS OVERLAP. No cut-off separates them cleanly, so any")
            print("threshold here would be a guess dressed as a measurement. Report this")
            print("rather than picking a number.")
            return 1

        gap = low_fitting - high_other
        # Place HIGH inside the gap, nearer the lower edge so a genuine fit is not
        # excluded by a small future shift in the distribution.
        high = round(float(high_other) + float(gap) * 0.35, 3)
        # MEDIUM separates "worth showing" from noise: the midpoint of the
        # non-fitting scores, so roughly half of them read as weak.
        ordered_others = sorted(others)
        medium = round(float(ordered_others[len(ordered_others) // 2]), 3)

        print(f"\nCLEAN SEPARATION. Gap between the two groups: {gap:.4f}")
        print(f"   ({high_other:.4f} .......... {low_fitting:.4f})")
        print(f"\nMATCH_HIGH_THRESHOLD   = {high}   (inside the gap)")
        print(f"MATCH_MEDIUM_THRESHOLD = {medium}   (median of the non-fitting scores)")
        print("\nThese are OUR numbers, from OUR rows. They are much lower than NEVO's")
        print("0.88 / 0.72 because cosine similarity between a short problem statement")
        print("and a discipline description simply does not reach 0.9. That is a property")
        print("of the comparison, not a weakness in the match — which is why the screen")
        print("shows the BAND WORD and the reason sentence, not the raw number.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
