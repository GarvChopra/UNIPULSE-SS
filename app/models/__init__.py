"""Re-exports every model so Alembic autogenerate sees the whole schema.

A model that is not imported here is invisible to `flask db migrate`, and the
migration it silently omits surfaces on the deploy that matters.
"""

from __future__ import annotations

from .accounts import Institution, InstitutionCapability, Partner, User
from .challenges import Challenge, ChallengeAcceptance
from .learning import ProgramOutcome, Reflection
from .projects import (
    Deliverable,
    IPDeclaration,
    Milestone,
    Outcome,
    Project,
    Startup,
)
from .proposals import Offer, Proposal, ProjectMentor, Team, TeamMember
from .reports import Cluster, Report, ReportLink
from .shared import (
    Attestation,
    Domain,
    Evidence,
    EventLog,
    Message,
    Notification,
    Region,
)

__all__ = [
    "Attestation",
    "Challenge",
    "ChallengeAcceptance",
    "Cluster",
    "Deliverable",
    "Domain",
    "Evidence",
    "EventLog",
    "IPDeclaration",
    "Institution",
    "InstitutionCapability",
    "Message",
    "Milestone",
    "Notification",
    "Offer",
    "Outcome",
    "Partner",
    "ProgramOutcome",
    "Project",
    "ProjectMentor",
    "Proposal",
    "Reflection",
    "Region",
    "Report",
    "ReportLink",
    "Startup",
    "Team",
    "TeamMember",
    "User",
]
