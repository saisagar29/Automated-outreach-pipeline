from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: Any = None):
        super().__init__(message)
        self.status = status
        self.body = body


@dataclass(slots=True)
class JsonHttpClient:
    timeout: float = 30.0
    retries: int = 3
    backoff_seconds: float = 1.0

    def post_json(self, url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("POST", url, headers, payload)

    def _request_json(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
    ) -> dict[str, Any]:
        request_headers = {"Content-Type": "application/json", **headers}
        data = json.dumps(payload or {}).encode("utf-8")

        for attempt in range(1, self.retries + 1):
            request = Request(url, data=data, headers=request_headers, method=method)
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    raw = response.read().decode("utf-8")
                    return json.loads(raw) if raw else {}
            except HTTPError as exc:
                raw = exc.read().decode("utf-8", errors="replace")
                parsed = _try_parse_json(raw)
                if exc.code == 429 and attempt < self.retries:
                    retry_after = exc.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else self.backoff_seconds * attempt
                    time.sleep(delay)
                    continue
                if exc.code >= 500 and attempt < self.retries:
                    time.sleep(self.backoff_seconds * attempt)
                    continue
                raise ApiError(f"{method} {url} failed with HTTP {exc.code}", exc.code, parsed) from exc
            except URLError as exc:
                if attempt < self.retries:
                    time.sleep(self.backoff_seconds * attempt)
                    continue
                raise ApiError(f"{method} {url} failed: {exc.reason}") from exc

        raise ApiError(f"{method} {url} failed after {self.retries} attempts")


def _try_parse_json(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw

