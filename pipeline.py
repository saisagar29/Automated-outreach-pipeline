from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


JsonDict = dict[str, Any]


@dataclass(slots=True)
class Company:
    domain: str
    name: str = ""
    description: str = ""
    industry: str = ""
    size: str = ""
    country: str = ""
    score: float | None = None
    metadata: JsonDict = field(default_factory=dict)


@dataclass(slots=True)
class Contact:
    person_id: str = ""
    first_name: str = ""
    last_name: str = ""
    full_name: str = ""
    title: str = ""
    linkedin_url: str = ""
    company_domain: str = ""
    company_name: str = ""
    metadata: JsonDict = field(default_factory=dict)


@dataclass(slots=True)
class Lead:
    contact: Contact
    email: str
    email_status: str = "VERIFIED"
    metadata: JsonDict = field(default_factory=dict)


@dataclass(slots=True)
class EmailDraft:
    lead: Lead
    subject: str
    text: str
    html: str


@dataclass(slots=True)
class SendResult:
    email: str
    status: str
    message_id: str = ""
    error: str = ""


@dataclass(slots=True)
class PipelineResult:
    seed_domain: str
    companies: list[Company]
    contacts: list[Contact]
    leads: list[Lead]
    drafts: list[EmailDraft]
    send_results: list[SendResult]
    run_dir: str

    def to_dict(self) -> JsonDict:
        return asdict(self)

