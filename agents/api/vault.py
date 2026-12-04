"""OCI Vault secret reader with Instance Principal authentication."""

from __future__ import annotations

import base64
import logging
import time

logger = logging.getLogger(__name__)

_cache: dict[str, tuple[str, float]] = {}
_CACHE_TTL = 300  # seconds


def _build_client():  # -> oci.secrets.SecretsClient
    import oci
    import oci.auth.signers

    try:
        signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
        return oci.secrets.SecretsClient(config={}, signer=signer)
    except Exception as exc:
        logger.info("vault: Instance Principal unavailable (%s), falling back to config file", exc)
        config = oci.config.from_file()
        return oci.secrets.SecretsClient(config)


_client = None


def _get_client():
    global _client
    if _client is None:
        _client = _build_client()
    return _client


def get_secret(secret_ocid: str) -> str:
    """Read a secret from OCI Vault by OCID.

    Results are cached in-memory for ``_CACHE_TTL`` seconds to avoid
    repeated API calls.
    """
    now = time.monotonic()
    if secret_ocid in _cache:
        value, expires = _cache[secret_ocid]
        if now < expires:
            return value

    client = _get_client()
    resp = client.get_secret_bundle(secret_id=secret_ocid, stage="CURRENT")
    b64_content = resp.data.secret_bundle_content.content
    value = base64.b64decode(b64_content).decode()

    _cache[secret_ocid] = (value, now + _CACHE_TTL)
    return value
