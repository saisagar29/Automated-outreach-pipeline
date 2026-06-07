from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from outreach_pipeline.clients.mock import MockBrevoClient, MockOceanClient, MockProspeoClient
from outreach_pipeline.cli import normalize_domain
from outreach_pipeline.pipeline import OutreachPipeline, build_email_draft


class PipelineTests(unittest.TestCase):
    def test_normalize_domain(self) -> None:
        self.assertEqual(normalize_domain("https://Example.com/path"), "example.com")

    def test_mock_pipeline_writes_artifacts_without_sending(self) -> None:
        with TemporaryDirectory() as tmp:
            pipeline = OutreachPipeline(MockOceanClient(), MockProspeoClient(), MockBrevoClient(), output_root=tmp)
            result = pipeline.run("intercom.com", company_limit=2, contacts_per_company=1, max_emails=2, send_emails=False, approved=False)

            self.assertEqual(len(result.companies), 2)
            self.assertEqual(len(result.contacts), 2)
            self.assertEqual(len(result.leads), 2)
            self.assertEqual(result.send_results, [])
            self.assertTrue((Path(result.run_dir) / "leads.csv").exists())

    def test_send_requires_approval(self) -> None:
        with TemporaryDirectory() as tmp:
            pipeline = OutreachPipeline(MockOceanClient(), MockProspeoClient(), MockBrevoClient(), output_root=tmp)
            with self.assertRaises(RuntimeError):
                pipeline.run("intercom.com", 1, 1, 1, send_emails=True, approved=False)

    def test_email_copy_is_personalized(self) -> None:
        contact = MockProspeoClient().search_decision_makers(["helpscout.com"], 1)[0]
        lead = MockProspeoClient().enrich_verified_emails([contact])[0]
        draft = build_email_draft(lead, "intercom.com")

        self.assertIn(contact.first_name, draft.text)
        self.assertIn(contact.company_name, draft.subject)


if __name__ == "__main__":
    unittest.main()

