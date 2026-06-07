from __future__ import annotations

import argparse
import re
import sys

from .clients.brevo import BrevoClient
from .clients.mock import MockBrevoClient, MockOceanClient, MockProspeoClient
from .clients.ocean import OceanClient
from .clients.prospeo import ProspeoClient
from .config import Settings
from .pipeline import OutreachPipeline, summarize


DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$", re.IGNORECASE)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    seed_domain = normalize_domain(args.domain)

    if not DOMAIN_RE.match(seed_domain):
        parser.error(f"Invalid company domain: {args.domain!r}")

    if args.mock:
        ocean = MockOceanClient()
        prospeo = MockProspeoClient()
        brevo = MockBrevoClient()
    else:
        settings = Settings.from_env(require_live_keys=True)
        ocean = OceanClient(settings.ocean_api_token, settings.ocean_api_base)
        prospeo = ProspeoClient(settings.prospeo_api_key, settings.prospeo_api_base)
        brevo = BrevoClient(
            settings.brevo_api_key,
            settings.sender_email,
            settings.sender_name,
            settings.reply_to,
            settings.brevo_api_base,
        )

    pipeline = OutreachPipeline(ocean, prospeo, brevo, output_root=args.output_dir)

    # Run discovery/enrichment first, then send only after an explicit checkpoint.
    result = pipeline.run(
        seed_domain=seed_domain,
        company_limit=args.company_limit,
        contacts_per_company=args.contacts_per_company,
        max_emails=args.max_emails,
        send_emails=False,
        approved=False,
    )

    print(summarize(result.companies, result.contacts, result.leads, args.max_emails))
    print(f"\nRun artifacts: {result.run_dir}")

    if not args.send:
        print("\nDry run complete. Re-run with --send to fire emails after the checkpoint.")
        return 0

    approved = args.yes or confirm("\nType SEND to approve Brevo email sending: ")
    if not approved:
        print("Send cancelled.")
        return 1

    send_results = pipeline.send_drafts(result.drafts, result.run_dir, approved=True)
    sent = sum(1 for item in send_results if item.status in {"sent", "mock-sent"})
    failed = sum(1 for item in send_results if item.status == "failed")
    print(f"Email stage complete: {sent} sent, {failed} failed.")
    print(f"Send artifacts: {result.run_dir}")
    return 0 if failed == 0 else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the automated sourcing-to-mailing outreach pipeline.")
    parser.add_argument("domain", help="Seed customer domain, e.g. intercom.com")
    parser.add_argument("--company-limit", type=int, default=5, help="Number of Ocean lookalike companies to source.")
    parser.add_argument("--contacts-per-company", type=int, default=2, help="Decision-makers to keep per company.")
    parser.add_argument("--max-emails", type=int, default=10, help="Hard cap on outbound emails for this run.")
    parser.add_argument("--output-dir", default="runs", help="Directory for JSON/CSV run artifacts.")
    parser.add_argument("--send", action="store_true", help="Send emails through Brevo after the safety checkpoint.")
    parser.add_argument("--yes", action="store_true", help="Pre-approve the safety checkpoint. Useful for live demos.")
    parser.add_argument("--mock", action="store_true", help="Use deterministic mock data instead of paid APIs.")
    return parser


def normalize_domain(value: str) -> str:
    value = value.strip().lower()
    value = value.replace("https://", "").replace("http://", "").split("/", 1)[0]
    return value


def confirm(prompt: str) -> bool:
    return input(prompt).strip() == "SEND"


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
