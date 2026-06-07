from __future__ import annotations

from typing import Any

from ..http import ApiError, JsonHttpClient
from ..models import Contact, Lead


DECISION_MAKER_SENIORITIES = ["Founder/Owner", "C-Suite", "Vice President", "Head"]


class ProspeoClient:
    def __init__(self, api_key: str, base_url: str = "https://api.prospeo.io", http: JsonHttpClient | None = None):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.http = http or JsonHttpClient()

    def search_decision_makers(self, domains: list[str], per_company: int) -> list[Contact]:
        contacts: list[Contact] = []
        for domain in domains:
            payload = {
                "page": 1,
                "filters": {
                    "company": {"websites": {"include": [domain]}},
                    "person_seniority": {"include": DECISION_MAKER_SENIORITIES},
                },
            }
            try:
                response = self._post("/search-person", payload)
            except ApiError as exc:
                if _is_no_results(exc):
                    continue
                raise

            seen_for_company = 0
            for item in response.get("results", []):
                person = item.get("person") or {}
                company = item.get("company") or {}
                contact = _contact_from_prospeo(person, company, fallback_domain=domain)
                if contact.person_id or contact.linkedin_url or contact.full_name:
                    contacts.append(contact)
                    seen_for_company += 1
                if seen_for_company >= per_company:
                    break
        return dedupe_contacts(contacts)

    def enrich_verified_emails(self, contacts: list[Contact]) -> list[Lead]:
        leads: list[Lead] = []
        for contact in contacts:
            data: dict[str, Any] = {}
            if contact.person_id:
                data["person_id"] = contact.person_id
            elif contact.linkedin_url:
                data["linkedin_url"] = contact.linkedin_url
            else:
                data["full_name"] = contact.full_name
                data["company_website"] = contact.company_domain

            payload = {
                "only_verified_email": True,
                "enrich_mobile": False,
                "data": data,
            }
            try:
                response = self._post("/enrich-person", payload)
            except ApiError as exc:
                if _is_no_results(exc):
                    continue
                raise

            if response.get("error"):
                if response.get("error_code") in {"NO_MATCH", "NO_EMAIL", "NO_RESULT"}:
                    continue
                raise ApiError("Prospeo enrichment failed", body=response)

            person = response.get("person") or {}
            email_block = person.get("email") or {}
            email = email_block.get("email")
            status = email_block.get("status") or "UNKNOWN"
            if email and status == "VERIFIED":
                enriched_contact = merge_contact(contact, _contact_from_prospeo(person, response.get("company") or {}, contact.company_domain))
                leads.append(Lead(contact=enriched_contact, email=email, email_status=status, metadata=response))
        return dedupe_leads(leads)

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.http.post_json(
            f"{self.base_url}{path}",
            headers={"X-KEY": self.api_key},
            payload=payload,
        )


def _contact_from_prospeo(person: dict[str, Any], company: dict[str, Any], fallback_domain: str) -> Contact:
    first = str(person.get("first_name") or "")
    last = str(person.get("last_name") or "")
    full = str(person.get("full_name") or f"{first} {last}".strip())
    company_domain = str(company.get("domain") or company.get("website") or fallback_domain or "")
    company_domain = company_domain.replace("https://", "").replace("http://", "").strip("/").lower()
    return Contact(
        person_id=str(person.get("person_id") or ""),
        first_name=first,
        last_name=last,
        full_name=full,
        title=str(person.get("current_job_title") or ""),
        linkedin_url=str(person.get("linkedin_url") or ""),
        company_domain=company_domain,
        company_name=str(company.get("name") or ""),
        metadata={"person": person, "company": company},
    )


def merge_contact(original: Contact, enriched: Contact) -> Contact:
    return Contact(
        person_id=enriched.person_id or original.person_id,
        first_name=enriched.first_name or original.first_name,
        last_name=enriched.last_name or original.last_name,
        full_name=enriched.full_name or original.full_name,
        title=enriched.title or original.title,
        linkedin_url=enriched.linkedin_url or original.linkedin_url,
        company_domain=enriched.company_domain or original.company_domain,
        company_name=enriched.company_name or original.company_name,
        metadata={**original.metadata, **enriched.metadata},
    )


def dedupe_contacts(contacts: list[Contact]) -> list[Contact]:
    seen: set[str] = set()
    unique: list[Contact] = []
    for contact in contacts:
        key = (contact.person_id or contact.linkedin_url or f"{contact.full_name}|{contact.company_domain}").lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(contact)
    return unique


def dedupe_leads(leads: list[Lead]) -> list[Lead]:
    seen: set[str] = set()
    unique: list[Lead] = []
    for lead in leads:
        key = lead.email.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(lead)
    return unique


def _is_no_results(exc: ApiError) -> bool:
    return isinstance(exc.body, dict) and exc.body.get("error_code") in {"NO_RESULTS", "NO_MATCH", "NO_EMAIL"}

