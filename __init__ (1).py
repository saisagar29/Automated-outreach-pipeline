from __future__ import annotations

from typing import Any

from ..http import JsonHttpClient
from ..models import Company


class OceanClient:
    def __init__(self, api_token: str, base_url: str = "https://api.ocean.io", http: JsonHttpClient | None = None):
        self.api_token = api_token
        self.base_url = base_url.rstrip("/")
        self.http = http or JsonHttpClient()

    def find_lookalike_companies(self, seed_domain: str, limit: int) -> list[Company]:
        payload: dict[str, Any] = {
            "size": limit,
            "companiesFilters": {
                "lookalikeDomains": [seed_domain],
                "companyMatchingMode": "precise",
                "excludeDomains": [seed_domain],
            },
            "fields": [
                "domain",
                "name",
                "description",
                "industries",
                "industryCategories",
                "companySize",
                "primaryCountry",
                "medias",
            ],
        }
        response = self.http.post_json(
            f"{self.base_url}/v3/search/companies",
            headers={"X-Api-Token": self.api_token},
            payload=payload,
        )
        companies: list[Company] = []
        for item in response.get("companies", []):
            raw_company = item.get("company", item)
            company = _company_from_ocean(raw_company, score=item.get("score") or item.get("relevance"))
            if company.domain:
                companies.append(company)
        return companies


def _company_from_ocean(raw: dict[str, Any], score: Any = None) -> Company:
    industries = raw.get("industries") or raw.get("industryCategories") or []
    return Company(
        domain=str(raw.get("domain") or "").lower().strip(),
        name=str(raw.get("name") or raw.get("legalName") or ""),
        description=str(raw.get("description") or ""),
        industry=", ".join(industries[:3]) if isinstance(industries, list) else str(industries),
        size=str(raw.get("companySize") or ""),
        country=str(raw.get("primaryCountry") or ""),
        score=_as_float(score),
        metadata=raw,
    )


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

