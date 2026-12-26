"""Live Aadhaar OTP Verification Service via authorized UIDAI Gateway (Sandbox.co.in)."""

from __future__ import annotations

import logging
import os
import re
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

SANDBOX_AUTH_URL = "https://api.sandbox.co.in/authenticate"
SANDBOX_OTP_GENERATE_URL = "https://api.sandbox.co.in/kyc/aadhaar/okyc/otp"
SANDBOX_OTP_VERIFY_URL = "https://api.sandbox.co.in/kyc/aadhaar/okyc/otp/verify"

_cached_auth: tuple[str, str] | None = None


def get_credentials() -> tuple[str, str]:
    settings = get_settings()
    api_key = (settings.sandbox_api_key or os.getenv("SANDBOX_API_KEY") or "").strip()
    api_secret = (settings.sandbox_api_secret or os.getenv("SANDBOX_API_SECRET") or "").strip()
    if not api_key or not api_secret:
        raise ValueError("Aadhaar verification gateway credentials are not configured.")
    return api_key, api_secret


async def get_sandbox_access_token() -> str:
    """Retrieve or refresh Sandbox.co.in JWT access token."""
    global _cached_auth
    api_key, api_secret = get_credentials()
    if _cached_auth is not None and _cached_auth[0] == api_key:
        return _cached_auth[1]

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(
                SANDBOX_AUTH_URL,
                headers={
                    "x-api-key": api_key,
                    "x-api-secret": api_secret,
                    "x-api-version": "1.0",
                    "Content-Type": "application/json",
                },
                json={},
            )
    except httpx.HTTPError as exc:
        logger.error("Sandbox gateway authentication request error: %s", type(exc).__name__)
        raise ValueError("Aadhaar verification gateway authentication is unavailable.") from exc

    if res.status_code != 200:
        logger.error("Sandbox gateway authentication failed with status=%s", res.status_code)
        raise ValueError("Failed to authenticate with Aadhaar gateway.")

    data = res.json()
    token = data.get("access_token")
    if not isinstance(token, str) or not token:
        raise ValueError("No access token returned by Aadhaar gateway.")
    _cached_auth = (api_key, token)
    return token


async def generate_live_aadhaar_otp(aadhaar_number: str) -> dict[str, Any]:
    """Dispatch real-time UIDAI SMS OTP to citizen's registered mobile phone."""
    global _cached_auth
    clean_digits = re.sub(r"\D", "", aadhaar_number)
    if len(clean_digits) != 12:
        raise ValueError("Aadhaar Number must be exactly 12 digits.")

    token = await get_sandbox_access_token()
    api_key, _ = get_credentials()

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            res = await client.post(
                SANDBOX_OTP_GENERATE_URL,
                headers={
                    "Authorization": token,
                    "x-api-key": api_key,
                    "x-api-version": "1.0",
                    "Content-Type": "application/json",
                },
                json={
                    "@entity": "in.co.sandbox.kyc.aadhaar.okyc.otp.request",
                    "aadhaar_number": clean_digits,
                    "consent": "Y",
                    "reason": "Skill Passport academic identity verification",
                },
            )

            if res.status_code == 401:
                _cached_auth = None
                token = await get_sandbox_access_token()
                res = await client.post(
                    SANDBOX_OTP_GENERATE_URL,
                    headers={
                        "Authorization": token,
                        "x-api-key": api_key,
                        "x-api-version": "1.0",
                        "Content-Type": "application/json",
                    },
                    json={
                        "@entity": "in.co.sandbox.kyc.aadhaar.okyc.otp.request",
                        "aadhaar_number": clean_digits,
                        "consent": "Y",
                        "reason": "Skill Passport academic identity verification",
                    },
                )
    except httpx.HTTPError as exc:
        logger.error("Aadhaar OTP generate request failed: %s", type(exc).__name__)
        raise ValueError("Aadhaar OTP service is temporarily unavailable.") from exc

    if res.status_code not in (200, 201):
        logger.error("Aadhaar OTP generate failed with status=%s", res.status_code)
        raise ValueError("Aadhaar OTP request was rejected by the gateway.")

    result = res.json()
    data = result.get("data") if isinstance(result, dict) else None
    if not isinstance(data, dict):
        raise TypeError("Invalid response payload returned by Aadhaar OTP gateway.")
    reference_id = data.get("reference_id") or data.get("ref_id")
    if not reference_id:
        raise ValueError("Aadhaar OTP gateway did not return an OTP reference ID.")
    return {
        "reference_id": str(reference_id),
        "masked_aadhaar": f"XXXX-XXXX-{clean_digits[-4:]}",
        "message": "Real-Time UIDAI OTP dispatched to your registered mobile phone.",
    }


async def verify_live_aadhaar_otp(reference_id: str, otp: str) -> dict[str, Any]:
    """Verify live SMS OTP with UIDAI and require explicit gateway confirmation."""
    global _cached_auth
    clean_ref = reference_id.strip()
    if not clean_ref:
        raise ValueError("OTP reference ID is required.")
    clean_otp = re.sub(r"\D", "", otp)
    if len(clean_otp) != 6:
        raise ValueError("OTP must be exactly 6 digits.")

    token = await get_sandbox_access_token()
    api_key, _ = get_credentials()

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            res = await client.post(
                SANDBOX_OTP_VERIFY_URL,
                headers={
                    "Authorization": token,
                    "x-api-key": api_key,
                    "x-api-version": "1.0",
                    "Content-Type": "application/json",
                },
                json={
                    "@entity": "in.co.sandbox.kyc.aadhaar.okyc.request",
                    "reference_id": clean_ref,
                    "otp": clean_otp,
                },
            )
            if res.status_code == 401:
                _cached_auth = None
                token = await get_sandbox_access_token()
                res = await client.post(
                    SANDBOX_OTP_VERIFY_URL,
                    headers={
                        "Authorization": token,
                        "x-api-key": api_key,
                        "x-api-version": "1.0",
                        "Content-Type": "application/json",
                    },
                    json={
                        "@entity": "in.co.sandbox.kyc.aadhaar.okyc.request",
                        "reference_id": clean_ref,
                        "otp": clean_otp,
                    },
                )
    except httpx.HTTPError as exc:
        logger.error("Aadhaar OTP verify request failed: %s", type(exc).__name__)
        raise ValueError("Aadhaar OTP verification gateway is unavailable.") from exc

    if res.status_code not in (200, 201):
        logger.warning("Aadhaar OTP verify rejected with status=%s", res.status_code)
        raise ValueError("Aadhaar OTP verification failed.")

    result = res.json()
    data = result.get("data") if isinstance(result, dict) else None
    if not isinstance(data, dict):
        raise TypeError("Aadhaar OTP gateway returned an invalid verification response.")

    status_value = str(data.get("status") or "").strip().upper()
    if status_value not in {"VALID", "SUCCESS", "VERIFIED"}:
        raise ValueError("Aadhaar OTP verification could not be confirmed.")

    # Zero-PII compliance: discard all gateway demographic fields (name/DOB/gender/address/photo).
    return {
        "status": "VALID",
        "is_verified": True,
        "verification_tier": "verified",
        "confidence_multiplier": 1.00,
        "message": "Aadhaar Identity verified with UIDAI confirmation.",
    }
