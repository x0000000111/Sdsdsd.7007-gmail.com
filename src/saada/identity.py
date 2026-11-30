"""Trusted-principal boundary and fail-closed authorization primitives.

This module does not verify JWT signatures or contact an identity provider.
Only a configured verifier adapter may return claims after cryptographic
verification of issuer, audience, signature, time bounds, and key rotation.
"""

from dataclasses import dataclass
from typing import Mapping, Protocol


class TokenVerificationError(ValueError):
    """Raised when a credential cannot be verified."""


class TokenVerifier(Protocol):
    """Adapter contract for a real OIDC/Firebase/Identity Platform verifier."""

    def verify(self, token: str) -> Mapping[str, object]:
        """Return claims only after complete cryptographic/provider validation."""


@dataclass(frozen=True)
class Principal:
    """Minimal immutable identity established by a trusted verifier."""

    issuer: str
    subject: str
    audience: str
    role: str | None = None


@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    reason: str


def authenticate_bearer(
    authorization: str,
    *,
    verifier: TokenVerifier,
    expected_issuer: str,
    expected_audience: str,
) -> Principal:
    """Authenticate a bearer credential through an injected trusted verifier."""
    if not isinstance(authorization, str):
        raise TokenVerificationError("missing_credentials")
    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise TokenVerificationError("invalid_authorization_scheme")
    if not expected_issuer or not expected_audience:
        raise ValueError("identity issuer and audience must be configured")

    try:
        claims = verifier.verify(token.strip())
    except Exception as exc:
        raise TokenVerificationError("credential_verification_failed") from exc

    if not isinstance(claims, Mapping):
        raise TokenVerificationError("invalid_verified_claims")
    issuer = claims.get("iss")
    subject = claims.get("sub")
    audience = claims.get("aud")
    if issuer != expected_issuer:
        raise TokenVerificationError("issuer_mismatch")
    if not isinstance(subject, str) or not subject.strip():
        raise TokenVerificationError("subject_missing")
    audiences = [audience] if isinstance(audience, str) else audience
    if not isinstance(audiences, (list, tuple)) or expected_audience not in audiences:
        raise TokenVerificationError("audience_mismatch")

    return Principal(
        issuer=expected_issuer,
        subject=subject.strip(),
        audience=expected_audience,
        role=claims.get("saada_role") if isinstance(claims.get("saada_role"), str) else None,
    )


# Explicit application roles; no role is inferred from email or profile data.
_ROLE_PERMISSIONS = {
    "reader": frozenset({"status.read", "task.read"}),
    "operator": frozenset({"status.read", "task.read", "task.create", "task.transition"}),
    "security_reviewer": frozenset({"status.read", "task.read", "audit.append"}),
}


def authorize(
    principal: Principal | None,
    *,
    role: str | None,
    action: str,
) -> AuthorizationDecision:
    """Evaluate an explicit role grant; missing/unknown inputs are denied."""
    if principal is None:
        return AuthorizationDecision(False, "principal_required")
    if not isinstance(role, str) or role not in _ROLE_PERMISSIONS:
        return AuthorizationDecision(False, "unknown_or_missing_role")
    if not isinstance(action, str) or not action.strip():
        return AuthorizationDecision(False, "invalid_action")
    if action not in _ROLE_PERMISSIONS[role]:
        return AuthorizationDecision(False, "role_scope_denied")
    return AuthorizationDecision(True, "explicit_role_permission")
