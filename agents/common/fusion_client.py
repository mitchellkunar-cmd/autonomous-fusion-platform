"""REST API client for Oracle Fusion Cloud."""

from __future__ import annotations

import base64
import logging

import httpx

from common.schemas import ConnectionProfile

logger = logging.getLogger(__name__)


class FusionClient:
    """Makes REST calls to Oracle Fusion Cloud endpoints.

    By default, supports GET/POST/PUT/PATCH.  Set ``read_only=True`` to block
    all mutating methods (backward-compatible with the original test-agent client).
    """

    _WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    def __init__(
        self,
        profile: ConnectionProfile,
        read_only: bool = False,
        timeout: float = 60.0,
    ) -> None:
        self._profile = profile
        self._base_url = profile.base_url.rstrip("/")
        self._read_only = read_only
        self._client = httpx.Client(timeout=timeout)

    # ------------------------------------------------------------------
    # Read methods
    # ------------------------------------------------------------------

    def get(
        self,
        endpoint: str,
        params: dict[str, str] | None = None,
    ) -> dict:
        """Execute a GET request against Oracle Fusion REST API."""
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        response = self._client.get(url, headers=headers, params=params or {})
        response.raise_for_status()
        return response.json()

    def get_items(self, endpoint: str, params: dict[str, str] | None = None) -> list[dict]:
        """Execute a GET and return the ``items`` array from the response."""
        data = self.get(endpoint, params)
        return data.get("items", [])

    def get_count(self, endpoint: str, params: dict[str, str] | None = None) -> int:
        """Execute a GET and return the item count."""
        data = self.get(endpoint, params)
        return data.get("count", len(data.get("items", [])))

    # ------------------------------------------------------------------
    # Write methods (blocked when read_only=True)
    # ------------------------------------------------------------------

    def post(self, endpoint: str, json_body: dict | None = None) -> dict:
        """POST to a Fusion REST endpoint."""
        self._check_write_allowed("POST")
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        response = self._client.post(url, headers=headers, json=json_body or {})
        response.raise_for_status()
        return response.json()

    def put(self, endpoint: str, json_body: dict | None = None) -> dict:
        """PUT to a Fusion REST endpoint."""
        self._check_write_allowed("PUT")
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        response = self._client.put(url, headers=headers, json=json_body or {})
        response.raise_for_status()
        return response.json()

    def patch(self, endpoint: str, json_body: dict | None = None) -> dict:
        """PATCH a Fusion REST endpoint."""
        self._check_write_allowed("PATCH")
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        response = self._client.patch(url, headers=headers, json=json_body or {})
        response.raise_for_status()
        return response.json()

    def delete(self, endpoint: str) -> dict:
        """DELETE a Fusion REST endpoint. Returns an empty dict on 204."""
        self._check_write_allowed("DELETE")
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        response = self._client.delete(url, headers=headers)
        response.raise_for_status()
        if response.status_code == 204 or not response.content:
            return {}
        try:
            return response.json()
        except Exception:
            return {"status_code": response.status_code, "text": response.text}

    def post_binary(
        self,
        endpoint: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> dict:
        """POST binary data (for UCM/FBDI file upload)."""
        self._check_write_allowed("POST")
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        headers["Content-Type"] = content_type
        response = self._client.post(url, headers=headers, content=data)
        response.raise_for_status()
        return response.json()

    # ------------------------------------------------------------------
    # ESS job methods
    # ------------------------------------------------------------------

    def get_ess_job_status(self, request_id: int) -> dict:
        """Query the ESS job status endpoint for a specific request."""
        endpoint = f"/fscmRestApi/resources/11.13.18.05/erpintegrations/{request_id}"
        return self.get(endpoint)

    def get_ess_error_report(self, request_id: int) -> str:
        """Retrieve the error report text for an ESS job."""
        endpoint = (
            f"/fscmRestApi/resources/11.13.18.05/erpintegrations"
            f"/{request_id}/child/ERPIntegrationErrorReport"
        )
        data = self.get(endpoint)
        items = data.get("items", [])
        if items:
            return items[0].get("ErrorReport", "")
        return ""

    # ------------------------------------------------------------------
    # Backward-compatible test helper
    # ------------------------------------------------------------------

    def execute_test(
        self,
        endpoint: str,
        method: str = "GET",
        params: dict[str, str] | None = None,
    ) -> dict:
        """Execute a test query.  Only GET is allowed.

        Raises:
            ValueError: If method is not GET.
        """
        if method.upper() in self._WRITE_METHODS:
            raise ValueError(
                f"Method {method} is not allowed. FusionClient only supports read-only GET requests."
            )
        return self.get(endpoint, params)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _check_write_allowed(self, method: str) -> None:
        if self._read_only:
            raise ValueError(
                f"Method {method} is blocked: this FusionClient is read_only=True."
            )

    def _build_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "REST-Framework-Version": "4",
        }
        if self._profile.auth_token:
            headers["Authorization"] = f"Bearer {self._profile.auth_token}"
        elif self._profile.username:
            credentials = base64.b64encode(
                f"{self._profile.username}:{self._profile.password}".encode()
            ).decode()
            headers["Authorization"] = f"Basic {credentials}"
        return headers

    def close(self) -> None:
        self._client.close()


def create_fusion_client_from_request(
    *,
    fusion_base_url: str | None = None,
    fusion_username: str = "",
    fusion_password: str = "",
    fusion_auth_token: str = "",
    read_only: bool = False,
) -> FusionClient | None:
    """Create a FusionClient from per-request credentials.

    Falls back to ``AGENT_FUSION_BASE_URL`` for the URL if *fusion_base_url*
    is not provided.  Returns ``None`` if no URL is available or if no
    credentials are supplied (graceful skip).
    """
    from api.config import settings

    base_url = fusion_base_url or settings.fusion_base_url
    if not base_url:
        return None

    if not fusion_username and not fusion_auth_token:
        return None

    profile = ConnectionProfile(
        name="per-request",
        base_url=base_url,
        username=fusion_username,
        password=fusion_password,
        auth_token=fusion_auth_token,
    )
    return FusionClient(profile=profile, read_only=read_only)
