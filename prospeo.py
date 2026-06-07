from __future__ import annotations

from ..models import Company, Contact, EmailDraft, Lead, SendResult


class MockOceanClient:
    def find_lookalike_companies(self, seed_domain: str, limit: int) -> list[Company]:
        samples = [
            ("helpscout.com", "Help Scout", "Customer support platform for growing teams", "Customer Support SaaS"),
            ("zendesk.com", "Zendesk", "Customer service and engagement software", "Customer Experience"),
            ("freshworks.com", "Freshworks", "Business software for support and sales teams", "Business Software"),
            ("gorgias.com", "Gorgias", "Support automation for ecommerce teams", "Ecommerce Support"),
        ]
        return [
            Company(domain=domain, name=name, description=description, industry=industry, size="201-500", country="us", score=0.91 - index * 0.04)
            for index, (domain, name, description, industry) in enumerate(samples[:limit])
        ]


class MockProspeoClient:
    def search_decision_makers(self, domains: list[str], per_company: int) -> list[Contact]:
        contacts: list[Contact] = []
        for domain in domains:
            company = domain.split(".")[0].title()
            samples = [
                ("Avery", "Shah", "VP Revenue"),
                ("Maya", "Kapoor", "Chief Customer Officer"),
            ]
            for index, (first, last, title) in enumerate(samples[:per_company]):
                slug = f"{first.lower()}-{last.lower()}-{company.lower()}"
                contacts.append(
                    Contact(
                        person_id=f"mock-{domain}-{index}",
                        first_name=first,
                        last_name=last,
                        full_name=f"{first} {last}",
                        title=title,
                        linkedin_url=f"https://www.linkedin.com/in/{slug}",
                        company_domain=domain,
                        company_name=company,
                    )
                )
        return contacts

    def enrich_verified_emails(self, contacts: list[Contact]) -> list[Lead]:
        leads: list[Lead] = []
        for contact in contacts:
            local = f"{contact.first_name}.{contact.last_name}".lower()
            leads.append(Lead(contact=contact, email=f"{local}@{contact.company_domain}", email_status="VERIFIED"))
        return leads


class MockBrevoClient:
    def send(self, draft: EmailDraft) -> SendResult:
        return SendResult(email=draft.lead.email, status="mock-sent", message_id=f"mock-{draft.lead.email}")

