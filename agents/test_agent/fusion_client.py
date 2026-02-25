"""Read-only REST API client for Oracle Fusion Cloud validation queries."""

from __future__ import annotations

import httpx

from test_agent.schemas import ConnectionProfile


class FusionClient:
    """Makes read-only GET calls to Oracle Fusion REST endpoints.

    This client NEVER makes POST/PUT/DELETE calls — it only reads state
    for validation purposes.
    """

    _BLOCKED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    def __init__(self, profile: ConnectionProfile) -> None:
        self._profile = profile
        self._base_url = profile.base_url.rstrip("/")
        self._client = httpx.Client(timeout=60.0)

    def get(
        self,
        endpoint: str,
        params: dict[str, str] | None = None,
    ) -> dict:
        """Execute a GET request against Oracle Fusion REST API.

        Args:
            endpoint: REST API path (e.g. /fscmRestApi/resources/11.13.18.05/inventoryOrganizations)
            params: Optional query parameters (filters, fields, limit, etc.)

        Returns:
            Parsed JSON response as a dict.
        """
        url = f"{self._base_url}{endpoint}"
        headers = self._build_headers()
        response = self._client.get(url, headers=headers, params=params or {})
        response.raise_for_status()
        return response.json()

    def get_items(self, endpoint: str, params: dict[str, str] | None = None) -> list[dict]:
        """Execute a GET and return the 'items' array from the response.

        Oracle Fusion REST APIs return collections as {"items": [...], "count": N, ...}.
        """
        data = self.get(endpoint, params)
        return data.get("items", [])

    def get_count(self, endpoint: str, params: dict[str, str] | None = None) -> int:
        """Execute a GET and return the item count."""
        data = self.get(endpoint, params)
        return data.get("count", len(data.get("items", [])))

    def get_ess_job_status(self, request_id: int) -> dict:
        """Query the ESS job status endpoint for a specific request."""
        endpoint = f"/fscmRestApi/resources/11.13.18.05/erpintegrations/{request_id}"
        return self.get(endpoint)

    def get_ess_error_report(self, request_id: int) -> str:
        """Retrieve the error report text for an ESS job."""
        endpoint = f"/fscmRestApi/resources/11.13.18.05/erpintegrations/{request_id}/child/ERPIntegrationErrorReport"
        data = self.get(endpoint)
        items = data.get("items", [])
        if items:
            return items[0].get("ErrorReport", "")
        return ""

    def execute_test(
        self,
        endpoint: str,
        method: str = "GET",
        params: dict[str, str] | None = None,
    ) -> dict:
        """Execute a test query. Only GET is allowed.

        Raises:
            ValueError: If method is not GET.
        """
        if method.upper() in self._BLOCKED_METHODS:
            raise ValueError(
                f"Method {method} is not allowed. FusionClient only supports read-only GET requests."
            )
        return self.get(endpoint, params)

    def _build_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "REST-Framework-Version": "4",
        }
        if self._profile.auth_token:
            headers["Authorization"] = f"Bearer {self._profile.auth_token}"
        elif self._profile.username:
            import base64
            credentials = base64.b64encode(
                f"{self._profile.username}:{self._profile.password}".encode()
            ).decode()
            headers["Authorization"] = f"Basic {credentials}"
        return headers

    def close(self) -> None:
        self._client.close()
