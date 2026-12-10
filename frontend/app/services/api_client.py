"""Async REST client communicating exclusively with FastAPI backend."""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx

from frontend.app.services.client_config import DEFAULT_API_BASE_URL


class ApiClientError(Exception):
    """Raised when the FastAPI backend returns an error or is unreachable."""


class ApiClient:
    """HTTP client isolating the Flet desktop UI from backend/crawler internals."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: float = 20.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("API_BASE_URL") or DEFAULT_API_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else os.getenv("API_KEY", "")
        self.timeout = timeout

    def configure(self, *, base_url: str, api_key: str) -> None:
        """Update target FastAPI URL and X-API-Key live without restarting the desktop app."""
        self.base_url = (base_url or DEFAULT_API_BASE_URL).strip().rstrip("/")
        self.api_key = (api_key or "").strip()

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        raw_bytes: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        clean_params = {
            k: v for k, v in (params or {}).items() if v is not None and v != ""
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.request(
                    method,
                    url,
                    params=clean_params,
                    json=json_body,
                    headers=self._headers(),
                )
        except httpx.RequestError as exc:
            raise ApiClientError(f"Backend unreachable at {self.base_url}: {exc}") from exc

        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise ApiClientError(f"API HTTP {resp.status_code}: {detail}")

        if raw_bytes:
            return resp.content, dict(resp.headers)
        return resp.json()

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/health")

    async def get_statistics(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/statistics")

    async def start_crawler(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/crawler/start", json_body=payload)

    async def pause_crawler(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/crawler/pause")

    async def resume_crawler(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/crawler/resume")

    async def stop_crawler(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/crawler/stop")

    async def get_crawler_status(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/crawler/status")

    async def list_jobs(self, limit: int = 25) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/crawler/jobs", params={"limit": limit})

    async def get_job_detail(self, job_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/v1/crawler/jobs/{job_id}")

    async def get_schedule(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/crawler/schedule")

    async def update_schedule(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("PUT", "/api/v1/crawler/schedule", json_body=payload)

    async def list_listings(self, **filters: Any) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/listings", params=filters)

    async def get_listing_detail(self, listing_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/v1/listings/{listing_id}")

    async def fetch_listing_contact(
        self, listing_id: str, *, force_refresh: bool = False
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/api/v1/listings/{listing_id}/fetch-contact",
            params={"force_refresh": "true" if force_refresh else "false"},
        )

    async def get_divar_auth_status(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/divar-auth/status")

    async def request_divar_otp(self, phone: str) -> dict[str, Any]:
        return await self._request(
            "POST", "/api/v1/divar-auth/otp/request", json_body={"phone": phone}
        )

    async def confirm_divar_otp(self, phone: str, code: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/v1/divar-auth/otp/confirm",
            json_body={"phone": phone, "code": code},
        )

    async def import_divar_token(
        self, token_input: str, *, phone_hint: Optional[str] = None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"token_input": token_input}
        if phone_hint and phone_hint.strip():
            payload["phone_hint"] = phone_hint.strip()
        return await self._request("POST", "/api/v1/divar-auth/token", json_body=payload)

    async def update_divar_auth_settings(self, daily_quota_limit: int) -> dict[str, Any]:
        return await self._request(
            "PUT",
            "/api/v1/divar-auth/settings",
            json_body={"daily_quota_limit": daily_quota_limit},
        )

    async def logout_divar(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/divar-auth/logout")

    async def preview_contact_queue(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/divar-auth/queue/preview", json_body=payload)

    async def start_contact_queue(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/divar-auth/queue/start", json_body=payload)

    async def pause_contact_queue(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/divar-auth/queue/pause")

    async def resume_contact_queue(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/divar-auth/queue/resume")

    async def stop_contact_queue(self) -> dict[str, Any]:
        return await self._request("POST", "/api/v1/divar-auth/queue/stop")

    async def get_contact_queue_status(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/divar-auth/queue/status")

    async def get_data_quality(
        self, quality_flag: Optional[str] = None, page: int = 1, page_size: int = 50
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/api/v1/data-quality",
            params={"quality_flag": quality_flag, "page": page, "page_size": page_size},
        )

    async def list_neighborhoods(
        self, district: Optional[str] = None, search: Optional[str] = None
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/api/v1/neighborhoods",
            params={"district": district, "search": search},
        )

    async def preview_export(self, **params: Any) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/export/preview", params=params)

    async def download_export(self, **params: Any) -> tuple[bytes, dict[str, str]]:
        return await self._request("GET", "/api/v1/export", params=params, raw_bytes=True)
