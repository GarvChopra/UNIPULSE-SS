"""Write the HAND-AUTHORED capability descriptions, and keep them separable forever.

WHY THIS FILE EXISTS. Option A was tried first and hit a real ceiling: measured
2026-09-02, GL Bajaj publishes department history rather than capability, only 3
of 20 departments list laboratories, and faculty pages give "Ph.D" with no
subject. The routing engine cannot match a three-sentence problem statement
against a 31-character department name, and no threshold fixes that.

THE TWO RULES THAT COLLIDE HERE, AND HOW THE COLLISION IS RESOLVED.

  CLAUDE.md, the MVP contract:   "Hand-authored data is legitimate: institution
                                  capability profiles, department lists ..."
  CLAUDE.md, the data standard:  "Nothing self-authored may sit in a dataset. A
                                  mapping or judgment you produced is an
                                  editorial decision to be owned as one, in
                                  prose — never a column that reads like data."

Resolved by three constraints, all of them load-bearing:

  1. SEPARATE FILE, NAMED "authored". Nothing here is ever written into
     institution-capabilities.csv, which stays purely primary-sourced. Anyone
     can delete this file and be left with only collected facts.

  2. DISCIPLINE-LEVEL ONLY, NEVER INSTITUTION-LEVEL. Each description says what
     a field of study covers. NOT ONE WORD claims anything about a particular
     college: no lab it owns, no faculty member's research, no project it has
     done. "Civil engineering covers drainage and geotechnical investigation" is
     knowledge about the discipline. "GL Bajaj has a geotechnical lab" would be
     a fabricated institutional fact, and appears nowhere.

  3. IT IS MATCHING INPUT, NOT A DISPLAYED CLAIM. The engine embeds this text to
     decide relevance. The reason sentence a judge reads still says
     "Civil Engineering (matched at department level)" — the department name and
     its level, both primary-sourced. The authored prose is never shown as
     though the institution wrote it.

A FOURTH PROPERTY, WHICH IS A METHOD BENEFIT RATHER THAN A RULE: because the
text is per discipline, every college's Civil Engineering gets the SAME words.
A college cannot rank higher for having a better-written website. What
differentiates institutions is which disciplines they actually have — which is
the thing the routing engine should be measuring in the first place.

Run:  .venv\\Scripts\\python scripts\\author_capability_text.py
Writes: demo-data/capability-descriptions-AUTHORED.csv   (gitignored)
"""

from __future__ import annotations

import csv
import datetime as dt
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "demo-data" / "institution-capabilities.csv"
OUT = ROOT / "demo-data" / "capability-descriptions-AUTHORED.csv"

# ── The authored text. Discipline knowledge, nothing institution-specific. ────
DISCIPLINES: dict[str, str] = {
    "civil": (
        "Civil engineering. Structural analysis and design of buildings and bridges; "
        "geotechnical investigation of soil and subsurface conditions; foundation design; "
        "surveying, levelling and topographic mapping; transportation and highway "
        "engineering; water resources engineering including drainage, storm water, "
        "flooding, irrigation, canals, groundwater recharge and watershed management; "
        "water supply and sanitation networks; environmental engineering including water "
        "quality, wastewater treatment and solid waste; construction materials, concrete "
        "technology and construction management."
    ),
    "environmental": (
        "Environmental science and engineering. Water quality assessment and monitoring; "
        "groundwater contamination and aquifer behaviour; air and soil pollution; "
        "hydrology and the water cycle; catchment and watershed studies; climate and "
        "seasonal variation; ecological impact assessment; waste management; remote "
        "sensing of land and water; environmental regulation and compliance."
    ),
    "electronics": (
        "Electronics and communication engineering. Sensor design and instrumentation; "
        "embedded systems and microcontrollers; data acquisition from physical "
        "measurements; wireless communication, IoT networks and low-power telemetry; "
        "signal processing; antenna and RF design; VLSI and circuit design; control "
        "systems; deploying electronic hardware in the field and reading measurements "
        "from remote locations."
    ),
    "electrical": (
        "Electrical engineering. Power generation, transmission and distribution; "
        "electrical machines and drives; power electronics and converters; renewable "
        "energy including solar and wind; energy storage and batteries; smart grid and "
        "load management; electrical safety; instrumentation and measurement; motor "
        "control and pumping systems."
    ),
    "mechanical": (
        "Mechanical engineering. Design and manufacture of machines and mechanical "
        "components; thermal and fluid systems including pumps, pipes and flow; "
        "materials and strength of materials; CAD and prototyping; fabrication and "
        "workshop practice; enclosures and housings for equipment placed outdoors; "
        "maintenance and reliability; robotics and automation; automotive and "
        "industrial systems."
    ),
    "computing": (
        "Computer science and engineering. Software design and development; databases "
        "and data management; algorithms and data structures; web and mobile "
        "applications; networks and distributed systems; cloud and backend services; "
        "cyber security; human-computer interaction; building the software that "
        "collects, stores and presents information to people."
    ),
    "data_ai": (
        "Data science, artificial intelligence and machine learning. Statistical "
        "modelling and prediction; forecasting from time-series measurements; anomaly "
        "and pattern detection; classification and clustering; data cleaning and "
        "integration from multiple sources; dashboards and visual analytics; computer "
        "vision; natural language processing; using historical data to anticipate a "
        "future condition such as a shortage, a failure or a peak."
    ),
    "it": (
        "Information technology. Applications and information systems; databases and "
        "reporting; networks and system administration; cloud services and deployment; "
        "integration between systems; data pipelines; web portals and dashboards; "
        "information security and access control."
    ),
    "health_medicine": (
        "Medical and health sciences. Clinical diagnosis and treatment; community and "
        "public health; epidemiology and disease surveillance; health screening camps "
        "and follow-up care; patient records and continuity of care; maternal and child "
        "health; nutrition; preventive medicine and immunisation; rural and primary "
        "health care delivery."
    ),
    "nursing_allied": (
        "Nursing and allied health sciences. Patient care and case follow-up; community "
        "health nursing and home visits; screening, triage and referral; physiotherapy "
        "and rehabilitation; medical laboratory technology and diagnostics; health "
        "education and counselling; supporting patients between hospital visits."
    ),
    "pharmacy": (
        "Pharmacy and pharmaceutical sciences. Drug formulation and delivery; "
        "pharmacology and therapeutics; medicine supply, storage and cold chain; "
        "adherence to treatment and dosing; pharmacovigilance and adverse effects; "
        "quality control of medicines; community pharmacy practice."
    ),
    "agriculture": (
        "Agricultural sciences. Crop production, agronomy and cropping systems; soil "
        "science, soil health and fertility; irrigation and water management for farms; "
        "plant protection, pests and disease; horticulture; seeds and plant breeding; "
        "post-harvest handling and storage; farm mechanisation; agricultural extension "
        "and advisory services to farmers."
    ),
    "biotech_bio": (
        "Biotechnology and biosciences. Microbiology and molecular biology; "
        "bioremediation and biological treatment; water and food testing for biological "
        "contamination; genetics and plant tissue culture; fermentation and bioprocess; "
        "enzymes and biomaterials; laboratory analysis of biological samples."
    ),
    "disaster": (
        "Disaster management. Hazard and vulnerability assessment; flood and drought "
        "risk; early warning systems; emergency preparedness and response planning; "
        "risk mapping and zonation; climate adaptation and resilience; community "
        "disaster preparedness; post-disaster recovery and rehabilitation."
    ),
    "drone_geospatial": (
        "Drone technology and geospatial survey. Aerial survey and photogrammetry; "
        "terrain and elevation mapping; GIS and spatial analysis; remote sensing; "
        "mapping the extent of flooding, land use or damage; inspection of "
        "infrastructure from the air; ground-truthing and field data capture."
    ),
    "planning": (
        "Urban and regional planning, and architecture. Land use and settlement "
        "planning; urban infrastructure and services; storm water and drainage planning "
        "at settlement scale; housing and neighbourhood design; transport planning; "
        "regional development; municipal governance of physical development."
    ),
    "management": (
        "Management and business studies. Operations and supply chain; project "
        "management and scheduling; financial appraisal and costing; marketing and "
        "market research; organisational behaviour; entrepreneurship and new ventures; "
        "business analytics; public and social enterprise management."
    ),
    "law_governance": (
        "Law, justice and governance. Regulation and compliance; public administration "
        "and policy; rights, entitlements and grievance redress; local government law; "
        "environmental and land law; contracts and procurement; dispute resolution."
    ),
    "education": (
        "Education. Teaching and learning methods; curriculum design; teacher training; "
        "educational technology and digital learning; assessment; inclusive and special "
        "education; adult and community literacy; school administration."
    ),
    "sciences_basic": (
        "Basic sciences and mathematics. Physics, chemistry and mathematics as applied "
        "to engineering problems; measurement and error analysis; statistics and "
        "modelling; materials characterisation; analytical chemistry and laboratory "
        "testing; instrumentation fundamentals."
    ),
    "design_media": (
        "Design, media and communication. Product and industrial design; user interface "
        "and experience design; graphic and visual communication; film, video and "
        "storytelling; public awareness and campaign communication."
    ),
    "humanities": (
        "Humanities and social sciences. Social research methods; survey design and "
        "field study; community engagement and participatory methods; sociology of "
        "development; economics of public services; psychology and behaviour change; "
        "languages and communication."
    ),
    "vocational": (
        "Vocational and applied studies. Skill training and trades; applied technical "
        "practice; hands-on fabrication and maintenance; industry-linked skilling; "
        "field technician capability."
    ),
    "buddhist_studies": (
        "Buddhist studies and civilisation. Philosophy, history, culture, languages and "
        "religious studies. This is a humanities discipline and has no engineering, "
        "health or agricultural capability."
    ),
}

# ── The mapping. An editorial judgment, recorded per row so it is checkable. ──
# Order matters: the first pattern that matches wins.
RULES: list[tuple[str, str]] = [
    (r"buddhist", "buddhist_studies"),
    (r"civil", "civil"),
    (r"environmental scien|physics and environmental", "environmental"),
    (r"disaster", "disaster"),
    (r"drone|geoinformatic|geospatial|remote sensing", "drone_geospatial"),
    (r"urban and regional|architecture and regional|planning", "planning"),
    (r"agricultur", "agriculture"),
    (r"medical|medicine|dental", "health_medicine"),
    (r"nursing|allied health", "nursing_allied"),
    (r"pharmac", "pharmacy"),
    (r"bio-?scien|biotechnolog|bio science|chemistry and biochem", "biotech_bio"),
    (r"data scien|artificial intelligence|machine learning|analytics|mathematics and data",
     "data_ai"),
    (r"information technolog|computer applications|information and communication technolog",
     "it"),
    (r"computer|computing", "computing"),
    (r"electronics", "electronics"),
    (r"electrical", "electrical"),
    (r"mechanical|automobile|automotive|robotic", "mechanical"),
    (r"law|justice|governance", "law_governance"),
    (r"education", "education"),
    (r"management|business|mba|commerce", "management"),
    (r"design|media|film|entertainment", "design_media"),
    (r"vocational", "vocational"),
    (r"humanities|social scien|languages", "humanities"),
    (r"applied scien|physics|chemistry|mathematic|basic scien", "sciences_basic"),
]


def discipline_for(name: str, parent: str = "") -> str:
    text = f"{name} {parent}".lower()
    for pattern, key in RULES:
        if re.search(pattern, text):
            return key
    return ""


def main() -> int:
    rows = list(csv.DictReader(SOURCE.open(encoding="utf-8")))
    today = dt.date.today().isoformat()

    out_rows, unmapped = [], []
    for r in rows:
        name = r["name"].strip()
        key = discipline_for(name, r.get("parent", ""))
        if not key:
            unmapped.append(f"{r['institution'][:22]} / {name}")
        out_rows.append({
            "institution": r["institution"].strip(),
            "unit_type": r["unit_type"].strip(),
            "name": name,
            "assigned_discipline": key,
            "authored_description": DISCIPLINES.get(key, ""),
            "provenance": "HAND-AUTHORED, discipline-level. Not from the institution.",
            "scope": "Describes the FIELD OF STUDY only. Makes no claim about this institution.",
            "authored_on": today,
        })

    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(out_rows[0]))
        writer.writeheader()
        writer.writerows(out_rows)

    covered = sum(1 for r in out_rows if r["authored_description"])
    print(f"wrote {len(out_rows)} rows to {OUT.relative_to(ROOT)}")
    print(f"disciplines authored: {len(DISCIPLINES)}")
    print(f"rows given a description: {covered} of {len(out_rows)}")
    if unmapped:
        print(f"\nNOT MAPPED — left with no authored text rather than forced into a "
              f"discipline ({len(unmapped)}):")
        for u in unmapped:
            print(f"  - {u}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
