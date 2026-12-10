"""Authenticated Divar session client for OTP login, token inspection, and contact lookup.

Strict compliance boundaries:
- Never bypasses CAPTCHA, anti-bot challenges, or LoginPlatformDenied gates.
- Never rotates proxies or spoofs device fingerprints.
- Immediately reports auth_required / rate_limited / captcha_required states so callers halt safely.
"""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.app.utils.persian_text import normalize_digits

AUTH_OTP_URL = "https://api.divar.ir/v5/auth/authenticate"
AUTH_CONFIRM_URL = "https://api.divar.ir/v5/auth/confirm"
CONTACT_INFO_V2_URL = "https://api.divar.ir/v8/postcontact/web/contact_info_v2/{listing_id}"

_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_COOKIE_TOKEN_RE = re.compile(r"(?:^|[;\s'\"])token=([^\s;'\"]+)")
_COOKIE_DID_RE = re.compile(r"(?:^|[;\s'\"])did=([^\s;'\"]+)")
_AUTH_HEADER_RE = re.compile(r"(?:Bearer|Basic)\s+([A-Za-z0-9._~+/-]+=*)", re.IGNORECASE)

_IRAN_MOBILE_RE = re.compile(r"(?:\+?98|0098|0)?(9\d{9})")
_IRAN_LANDLINE_RE = re.compile(r"(?<!\d)(0\d{2,3}\d{7,8})(?!\d)")

_CAPTCHA_MARKERS = (
    "captcha",
    "recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "challenge-platform",
    "verify you are human",
)
_SUPPORT_MARKERS = (
    "call_support",
    "پشتیبانی",
    "گزارش",
    "support",
)
_CHAT_ONLY_MARKERS = (
    "چت",
    "chat",
    "شماره تماس مخفی",
    "مخفی شده",
    "امکان تماس تلفنی وجود ندارد",
    "call_disabled",
    "hidden",
)


@dataclass
class DivarOtpResult:
    """Outcome of requesting an SMS OTP code from Divar."""

    ok: bool
    status: str  # otp_sent | platform_denied | captcha_required | rate_limited | invalid_phone | error
    message: str
    http_status: Optional[int] = None


@dataclass
class DivarConfirmResult:
    """Outcome of confirming an SMS OTP code with Divar."""

    ok: bool
    status: str  # authenticated | invalid_code | platform_denied | captcha_required | rate_limited | error
    message: str
    auth_token: Optional[str] = None
    device_id: Optional[str] = None
    http_status: Optional[int] = None


@dataclass
class DivarContactResult:
    """Outcome of fetching seller contact info for a single listing token."""

    ok: bool
    status: str  # fetched | chat_only | hidden | unavailable | auth_required | rate_limited | captcha_required | not_found | error
    phone_number: Optional[str] = None
    message: str = ""
    http_status: Optional[int] = None
    refreshed_token: Optional[str] = None


def normalize_iran_phone(raw: str) -> str:
    """Normalize Iranian mobile number into canonical 11-digit 09xxxxxxxxx format."""
    if not raw or not raw.strip():
        raise ValueError("Phone number is required.")
    ascii_text = normalize_digits(raw).strip()
    compact = re.sub(r"[\s\-().]+", "", ascii_text)
    if compact.startswith("+98"):
        compact = "0" + compact[3:]
    elif compact.startswith("0098"):
        compact = "0" + compact[4:]
    elif compact.startswith("98") and len(compact) == 12:
        compact = "0" + compact[2:]
    elif compact.startswith("9") and len(compact) == 10:
        compact = "0" + compact

    if not re.fullmatch(r"09\d{9}", compact):
        raise ValueError(
            "Invalid Iranian mobile number. Expected 11-digit format starting with 09 (e.g. 09123456789)."
        )
    return compact


def mask_phone_number(phone: Optional[str]) -> Optional[str]:
    """Return privacy-masked representation like 0912***6789."""
    if not phone:
        return None
    clean = normalize_digits(phone).strip()
    if len(clean) >= 8:
        return f"{clean[:4]}***{clean[-4:]}"
    return "***"


def mask_token_preview(token: Optional[str]) -> Optional[str]:
    """Return short non-sensitive preview of a stored JWT token."""
    if not token:
        return None
    t = token.strip()
    if len(t) <= 16:
        return f"{t[:4]}...{t[-2:]}"
    return f"{t[:10]}...{t[-6:]}"


def extract_divar_token_from_input(raw_input: str) -> tuple[str, Optional[str]]:
    """Extract Divar JWT `token` and optional `did` from raw JWT, Cookie header, Authorization header, or cURL."""
    if not raw_input or not raw_input.strip():
        raise ValueError("Please paste your Divar session token or browser Cookie header.")

    text = raw_input.strip()
    device_id: Optional[str] = None
    did_match = _COOKIE_DID_RE.search(text)
    if did_match:
        device_id = did_match.group(1).strip().strip("\"'")

    token: Optional[str] = None
    cookie_match = _COOKIE_TOKEN_RE.search(text)
    if cookie_match:
        token = cookie_match.group(1).strip().strip("\"'")

    if not token:
        jwt_match = _JWT_RE.search(text)
        if jwt_match:
            token = jwt_match.group(0).strip()

    if not token:
        auth_match = _AUTH_HEADER_RE.search(text)
        if auth_match:
            token = auth_match.group(1).strip().strip("\"'")

    if not token:
        # Raw single-line token fallback
        single = text.strip().strip("\"'")
        if " " not in single and "\n" not in single and len(single) >= 24:
            token = single

    if not token or len(token) < 24:
        raise ValueError(
            "Could not find a valid Divar session token. Copy the 'token' cookie value "
            "(usually starts with 'eyJ...') or paste your browser Cookie / cURL snippet."
        )

    return token, device_id


def inspect_jwt_metadata(token: str) -> dict[str, Any]:
    """Safely base64url-decode JWT payload claims (without verifying upstream secret)."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        return {
            "is_jwt": False,
            "expires_at": None,
            "is_expired": False,
            "phone_claim": None,
            "subject": None,
        }

    try:
        payload_b64 = parts[1]
        padding = "=" * (-len(payload_b64) % 4)
        decoded = base64.urlsafe_b64decode(payload_b64 + padding)
        claims = json.loads(decoded.decode("utf-8"))
        if not isinstance(claims, dict):
            claims = {}
    except Exception:
        return {
            "is_jwt": False,
            "expires_at": None,
            "is_expired": False,
            "phone_claim": None,
            "subject": None,
        }

    expires_at: Optional[datetime] = None
    is_expired = False
    exp = claims.get("exp")
    if isinstance(exp, (int, float)) and exp > 0:
        try:
            expires_at = datetime.fromtimestamp(float(exp), tz=timezone.utc)
            is_expired = expires_at <= datetime.now(timezone.utc)
        except Exception:
            expires_at = None

    phone_claim: Optional[str] = None
    for key in ("phone", "phone_number", "mobile", "username"):
        val = claims.get(key)
        if isinstance(val, str) and val.strip():
            try:
                phone_claim = normalize_iran_phone(val)
                break
            except ValueError:
                pass

    sub = claims.get("sub")
    return {
        "is_jwt": True,
        "expires_at": expires_at,
        "is_expired": is_expired,
        "phone_claim": phone_claim,
        "subject": str(sub) if sub is not None else None,
    }


def _normalize_extracted_phone(text: str) -> Optional[str]:
    ascii_text = normalize_digits(text)
    compact = re.sub(r"[\s\-().]+", "", ascii_text)
    m_mobile = _IRAN_MOBILE_RE.search(compact)
    if m_mobile:
        return f"0{m_mobile.group(1)}"
    m_land = _IRAN_LANDLINE_RE.search(compact)
    if m_land:
        return m_land.group(1)
    return None


def _is_support_node(node: dict[str, Any]) -> bool:
    parts = [
        str(node.get("type", "")),
        str(node.get("widget_type", "")),
        str(node.get("title", "")),
        str(node.get("label", "")),
    ]
    action = node.get("action")
    if isinstance(action, dict):
        parts.append(str(action.get("type", "")))
    data = node.get("data")
    if isinstance(data, dict):
        parts.append(str(data.get("title", "")))
        d_act = data.get("action")
        if isinstance(d_act, dict):
            parts.append(str(d_act.get("type", "")))
    joined = " ".join(parts).lower()
    return any(marker in joined for marker in _SUPPORT_MARKERS)


def extract_phone_from_contact_payload(payload: dict[str, Any]) -> tuple[Optional[str], str]:
    """Extract seller phone number from Divar contact_info_v2 JSON response.

    Returns (phone_number, status) where status is one of:
    'fetched', 'chat_only', 'hidden', 'unavailable'.
    """
    if not isinstance(payload, dict):
        return None, "unavailable"

    candidates: list[str] = []

    def _walk(obj: Any) -> None:
        if isinstance(obj, dict):
            if _is_support_node(obj):
                return
            for key in ("phone_number", "phone", "mobile", "telephone"):
                val = obj.get(key)
                if isinstance(val, str) and val.strip():
                    norm = _normalize_extracted_phone(val)
                    if norm:
                        candidates.append(norm)
            # Check COPY_TO_CLIPBOARD / CALL_PHONE action payloads
            act_type = str(obj.get("type", "")).upper()
            if act_type in {"CALL_PHONE", "CALL", "COPY_TO_CLIPBOARD", "OPEN_DIALER"}:
                act_payload = obj.get("payload")
                if isinstance(act_payload, dict):
                    for k in ("phone_number", "value", "text", "number"):
                        v = act_payload.get(k)
                        if isinstance(v, str):
                            norm = _normalize_extracted_phone(v)
                            if norm:
                                candidates.append(norm)
            # Check title/value rows explicitly labeled as phone/contact
            title = str(obj.get("title", "")).strip()
            value = obj.get("value")
            if isinstance(value, str) and any(
                kw in title for kw in ("شماره", "تماس", "تلفن", "موبایل", "phone", "Phone")
            ):
                norm = _normalize_extracted_phone(value)
                if norm:
                    candidates.append(norm)
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    _walk(payload)

    # Prefer mobile 09xxxxxxxxx numbers if multiple candidates exist
    for c in candidates:
        if c.startswith("09") and len(c) == 11:
            return c, "fetched"
    if candidates:
        return candidates[0], "fetched"

    serialized = json.dumps(payload, ensure_ascii=False).lower()
    if any(m in serialized for m in ("مخفی", "hidden")):
        return None, "hidden"
    if any(m in serialized for m in _CHAT_ONLY_MARKERS):
        return None, "chat_only"
    return None, "unavailable"


def _has_captcha_marker(body: str) -> bool:
    low = (body or "").lower()
    return any(marker in low for marker in _CAPTCHA_MARKERS)


class DivarAuthContactClient:
    """Async HTTP client for Divar OTP authentication and authenticated contact_info_v2 lookup."""

    def __init__(
        self,
        *,
        client: Optional[httpx.AsyncClient] = None,
        timeout_sec: float = 20.0,
    ) -> None:
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            follow_redirects=True,
            timeout=timeout_sec,
            headers={
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
                "Origin": "https://divar.ir",
                "Referer": "https://divar.ir/",
            },
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def request_otp(self, phone: str) -> DivarOtpResult:
        """Request a Divar SMS OTP code for the normalized Iranian mobile number."""
        normalized = normalize_iran_phone(phone)
        try:
            resp = await self._client.post(
                AUTH_OTP_URL,
                json={"phone": normalized},
                headers={"Content-Type": "application/json"},
            )
        except httpx.HTTPError as exc:
            return DivarOtpResult(
                ok=False,
                status="error",
                message=f"Network error contacting Divar auth service: {exc}",
            )

        body = resp.text or ""
        if _has_captcha_marker(body):
            return DivarOtpResult(
                ok=False,
                status="captcha_required",
                http_status=resp.status_code,
                message=(
                    "Divar requires CAPTCHA verification for login. Please sign in to divar.ir "
                    "in your browser and connect your session token in Method 1."
                ),
            )
        if resp.status_code == 429:
            return DivarOtpResult(
                ok=False,
                status="rate_limited",
                http_status=429,
                message="Divar rate-limited OTP requests (HTTP 429). Wait before trying again.",
            )
        if resp.status_code == 403 or "loginplatformdenied" in body.lower():
            return DivarOtpResult(
                ok=False,
                status="platform_denied",
                http_status=resp.status_code,
                message=(
                    "Divar restricted direct API login (LoginPlatformDenied). Please sign in at "
                    "https://divar.ir in your browser and paste your session token / cookie."
                ),
            )
        if resp.status_code == 400 and "invalidphonenumber" in body.lower():
            return DivarOtpResult(
                ok=False,
                status="invalid_phone",
                http_status=400,
                message="Divar rejected the phone number format (InvalidPhoneNumber).",
            )
        if 200 <= resp.status_code < 300:
            return DivarOtpResult(
                ok=True,
                status="otp_sent",
                http_status=resp.status_code,
                message=f"OTP SMS requested for {mask_phone_number(normalized)}. Enter the code you receive.",
            )
        return DivarOtpResult(
            ok=False,
            status="error",
            http_status=resp.status_code,
            message=f"Divar OTP request failed (HTTP {resp.status_code}): {body[:200]}",
        )

    async def confirm_otp(self, phone: str, code: str) -> DivarConfirmResult:
        """Confirm an SMS OTP code and extract the Divar JWT token if issued."""
        normalized = normalize_iran_phone(phone)
        clean_code = normalize_digits(code).strip()
        if not clean_code:
            return DivarConfirmResult(
                ok=False,
                status="invalid_code",
                message="Verification code cannot be empty.",
            )

        try:
            resp = await self._client.post(
                AUTH_CONFIRM_URL,
                json={"phone": normalized, "code": clean_code},
                headers={"Content-Type": "application/json"},
            )
        except httpx.HTTPError as exc:
            return DivarConfirmResult(
                ok=False,
                status="error",
                message=f"Network error confirming OTP with Divar: {exc}",
            )

        body = resp.text or ""
        if _has_captcha_marker(body):
            return DivarConfirmResult(
                ok=False,
                status="captcha_required",
                http_status=resp.status_code,
                message=(
                    "Divar requires CAPTCHA verification. Sign in via your browser at divar.ir "
                    "and import the session token instead."
                ),
            )
        if resp.status_code == 429:
            return DivarConfirmResult(
                ok=False,
                status="rate_limited",
                http_status=429,
                message="Too many confirmation attempts (HTTP 429). Please wait.",
            )
        if resp.status_code == 403 or "loginplatformdenied" in body.lower():
            return DivarConfirmResult(
                ok=False,
                status="platform_denied",
                http_status=resp.status_code,
                message=(
                    "Divar denied direct API OTP confirmation (LoginPlatformDenied). Please sign in "
                    "on https://divar.ir in your browser and paste your 'token' cookie in Method 1."
                ),
            )

        if 200 <= resp.status_code < 300:
            token: Optional[str] = None
            device_id: Optional[str] = resp.cookies.get("did")
            try:
                data = resp.json()
                if isinstance(data, dict):
                    token = data.get("token") or data.get("access_token")
            except Exception:
                data = {}
            if not token:
                token = resp.cookies.get("token")
            if token:
                return DivarConfirmResult(
                    ok=True,
                    status="authenticated",
                    http_status=resp.status_code,
                    auth_token=str(token).strip(),
                    device_id=device_id,
                    message=f"Authenticated with Divar account {mask_phone_number(normalized)}.",
                )
            return DivarConfirmResult(
                ok=False,
                status="error",
                http_status=resp.status_code,
                message="Divar returned 200 OK but no session token was found in response or cookies.",
            )

        if resp.status_code in (400, 401):
            return DivarConfirmResult(
                ok=False,
                status="invalid_code",
                http_status=resp.status_code,
                message="Invalid or expired OTP code.",
            )

        return DivarConfirmResult(
            ok=False,
            status="error",
            http_status=resp.status_code,
            message=f"OTP confirmation failed (HTTP {resp.status_code}): {body[:200]}",
        )

    async def fetch_contact_info(
        self,
        listing_id: str,
        auth_token: str,
        *,
        device_id: Optional[str] = None,
    ) -> DivarContactResult:
        """Fetch seller contact info via Divar contact_info_v2 using the user's authenticated JWT."""
        token_clean = auth_token.strip()
        cookie_parts = [f"token={token_clean}"]
        if device_id:
            cookie_parts.append(f"did={device_id.strip()}")

        url = CONTACT_INFO_V2_URL.format(listing_id=listing_id.strip())
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token_clean}",
            "Cookie": "; ".join(cookie_parts),
            "Origin": "https://divar.ir",
            "Referer": f"https://divar.ir/v/{listing_id.strip()}",
        }

        try:
            resp = await self._client.post(url, json={}, headers=headers)
        except httpx.HTTPError as exc:
            return DivarContactResult(
                ok=False,
                status="error",
                message=f"Network error contacting Divar contact API: {exc}",
            )

        refreshed = resp.headers.get("X-JWT-REFRESH") or resp.headers.get("x-jwt-refresh")
        refreshed_token = refreshed.strip() if refreshed and len(refreshed.strip()) >= 24 else None
        body = resp.text or ""

        if _has_captcha_marker(body):
            return DivarContactResult(
                ok=False,
                status="captcha_required",
                http_status=resp.status_code,
                refreshed_token=refreshed_token,
                message="Divar presented a CAPTCHA/verification check; stopping contact lookups safely.",
            )

        if resp.status_code == 429:
            return DivarContactResult(
                ok=False,
                status="rate_limited",
                http_status=429,
                refreshed_token=refreshed_token,
                message="Divar rate-limited contact lookups for this account (HTTP 429). Halting immediately.",
            )

        if resp.status_code in (401, 403):
            return DivarContactResult(
                ok=False,
                status="auth_required",
                http_status=resp.status_code,
                message=(
                    f"Divar rejected the session token (HTTP {resp.status_code}). "
                    "Your session may have expired — please reconnect your Divar account."
                ),
            )

        if resp.status_code == 404:
            return DivarContactResult(
                ok=False,
                status="not_found",
                http_status=404,
                refreshed_token=refreshed_token,
                message=f"Listing '{listing_id}' no longer exists on Divar (HTTP 404).",
            )

        if 200 <= resp.status_code < 300:
            try:
                data = resp.json()
            except Exception:
                return DivarContactResult(
                    ok=False,
                    status="error",
                    http_status=resp.status_code,
                    refreshed_token=refreshed_token,
                    message="Divar returned non-JSON contact payload.",
                )
            phone, status_label = extract_phone_from_contact_payload(data)
            if phone:
                return DivarContactResult(
                    ok=True,
                    status="fetched",
                    phone_number=phone,
                    http_status=resp.status_code,
                    refreshed_token=refreshed_token,
                    message="Seller phone number retrieved successfully.",
                )
            return DivarContactResult(
                ok=True,
                status=status_label,
                phone_number=None,
                http_status=resp.status_code,
                refreshed_token=refreshed_token,
                message=(
                    "Seller only enabled Divar chat (no phone number exposed)."
                    if status_label == "chat_only"
                    else "Seller contact phone is hidden or unavailable for this listing."
                ),
            )

        return DivarContactResult(
            ok=False,
            status="error",
            http_status=resp.status_code,
            refreshed_token=refreshed_token,
            message=f"Unexpected Divar contact API response (HTTP {resp.status_code}).",
        )
