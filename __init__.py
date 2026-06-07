from __future__ import annotations

import csv
import html
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .models import Company, Contact, EmailDraft, Lead, PipelineResult, SendResult


class CompanySource(Protocol):
    def find_lookalike_companies(self, seed_domain: str, limit: int) -> list[Company]: ...


class ContactSource(Protocol):
    def search_decision_makers(self, domains: list[str], per_company: int) -> list[Contact]: ...
    def enrich_verified_emails(self, contacts: list[Contact]) -> list[Lead]: ...


class Mailer(Protocol):
    def send(self, draft: EmailDraft) -> SendResult: ...


class OutreachPipeline:
    def __init__(self, ocean: CompanySource, prospeo: ContactSource, brevo: Mailer, output_root: str | Path = "runs"):
        self.ocean = ocean
        self.prospeo = prospeo
        self.brevo = brevo
        self.output_root = Path(output_root)

    def run(
        self,
        seed_domain: str,
        company_limit: int,
        contacts_per_company: int,
        max_emails: int,
        send_emails: bool,
        approved: bool,
    ) -> PipelineResult:
        run_dir = self._create_run_dir(seed_domain)

        companies = self.ocean.find_lookalike_companies(seed_domain, company_limit)
        self._write_json(run_dir / "01_companies.json", [asdict(c) for c in companies])

        domains = [company.domain for company in companies if company.domain]
        contacts = self.prospeo.search_decision_makers(domains, contacts_per_company)
        self._write_json(run_dir / "02_contacts.json", [asdict(c) for c in contacts])

        leads = self.prospeo.enrich_verified_emails(contacts)
        leads = leads[:max_emails]
        self._write_json(run_dir / "03_leads.json", [_lead_to_dict(lead) for lead in leads])
        self._write_leads_csv(run_dir / "leads.csv", leads)

        drafts = [build_email_draft(lead, seed_domain) for lead in leads]
        self._write_json(run_dir / "04_email_drafts.json", [_draft_to_dict(draft) for draft in drafts])

        send_results: list[SendResult] = []
        if send_emails:
            if not approved:
                raise RuntimeError("Email send requested without approval. Re-run with --yes after reviewing the summary.")
            for draft in drafts:
                try:
                    send_results.append(self.brevo.send(draft))
                except Exception as exc:  # keep partial failures from killing the whole campaign
                    send_results.append(SendResult(email=draft.lead.email, status="failed", error=str(exc)))

        self._write_json(run_dir / "05_send_results.json", [asdict(r) for r in send_results])
        return PipelineResult(seed_domain, companies, contacts, leads, drafts, send_results, str(run_dir))

    def send_drafts(self, drafts: list[EmailDraft], run_dir: str | Path, approved: bool) -> list[SendResult]:
        if not approved:
            raise RuntimeError("Email send requested without approval.")

        send_results: list[SendResult] = []
        for draft in drafts:
            try:
                send_results.append(self.brevo.send(draft))
            except Exception as exc:
                send_results.append(SendResult(email=draft.lead.email, status="failed", error=str(exc)))

        self._write_json(Path(run_dir) / "05_send_results.json", [asdict(r) for r in send_results])
        return send_results

    def _create_run_dir(self, seed_domain: str) -> Path:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safe_domain = "".join(ch for ch in seed_domain.lower() if ch.isalnum() or ch in ".-").strip(".")
        run_dir = self.output_root / f"{timestamp}_{safe_domain}"
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    @staticmethod
    def _write_json(path: Path, data: object) -> None:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _write_leads_csv(path: Path, leads: list[Lead]) -> None:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["email", "name", "title", "company", "domain", "linkedin_url"])
            writer.writeheader()
            for lead in leads:
                writer.writerow(
                    {
                        "email": lead.email,
                        "name": lead.contact.full_name,
                        "title": lead.contact.title,
                        "company": lead.contact.company_name,
                        "domain": lead.contact.company_domain,
                        "linkedin_url": lead.contact.linkedin_url,
                    }
                )


def build_email_draft(lead: Lead, seed_domain: str) -> EmailDraft:
    contact = lead.contact
    first_name = contact.first_name or contact.full_name.split(" ", 1)[0] or "there"
    company = contact.company_name or contact.company_domain
    subject = f"Quick idea for {company}'s outbound motion"
    text = (
        f"Hi {first_name},\n\n"
        f"I was looking at {company} and noticed it sits close to the type of company we help around "
        f"automated outbound workflows.\n\n"
        "We help teams turn one strong customer signal into a sourced, enriched, and personalized outreach list "
        "without hand-copying data between tools. The useful part is cleaner targeting before any email goes out.\n\n"
        "Worth comparing notes for 10 minutes?\n\n"
        "Best,\n"
        "Outbound Team\n"
        f"\nContext seed: {seed_domain}"
    )
    html_body = "<br>".join(html.escape(line) for line in text.splitlines())
    return EmailDraft(lead=lead, subject=subject, text=text, html=f"<html><body>{html_body}</body></html>")


def summarize(companies: list[Company], contacts: list[Contact], leads: list[Lead], max_emails: int) -> str:
    lines = [
        "Safety checkpoint before email send",
        f"Companies sourced: {len(companies)}",
        f"Decision-makers found: {len(contacts)}",
        f"Verified emails ready: {len(leads)}",
        f"Max emails allowed this run: {max_emails}",
    ]
    for lead in leads[:max_emails]:
        lines.append(f"- {lead.email} | {lead.contact.full_name} | {lead.contact.title} | {lead.contact.company_domain}")
    return "\n".join(lines)


def _lead_to_dict(lead: Lead) -> dict[str, object]:
    return {
        "email": lead.email,
        "email_status": lead.email_status,
        "contact": asdict(lead.contact),
    }


def _draft_to_dict(draft: EmailDraft) -> dict[str, object]:
    return {
        "to": draft.lead.email,
        "name": draft.lead.contact.full_name,
        "subject": draft.subject,
        "text": draft.text,
    }
