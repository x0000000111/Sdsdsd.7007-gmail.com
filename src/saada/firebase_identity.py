"""Firebase Admin SDK verifier for Google Identity Platform ID tokens.

Uses Application Default Credentials; never reads service-account key files.
Install the optional firebase-admin dependency and set GOOGLE_CLOUD_PROJECT.
"""

import os


class FirebaseAdminTokenVerifier:
    """Verify Firebase/Identity Platform ID tokens and check revocation."""

    def __init__(self, project_id=None):
        configured_project = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT")
        if not configured_project:
            raise ValueError("GOOGLE_CLOUD_PROJECT must be configured")
        try:
            import firebase_admin
            from firebase_admin import auth
        except ImportError as exc:
            raise RuntimeError(
                "Install firebase-admin to enable Identity Platform authentication"
            ) from exc

        try:
            app = firebase_admin.get_app()
        except ValueError:
            app = firebase_admin.initialize_app(options={"projectId": configured_project})
        actual_project = app.project_id or configured_project
        if actual_project != configured_project:
            raise ValueError("Firebase Admin project does not match configured project")
        self._auth = auth
        self._project_id = configured_project

    def verify(self, token):
        """Return verified claims, rejecting revoked or disabled accounts."""
        claims = self._auth.verify_id_token(token, check_revoked=True)
        expected_issuer = f"https://securetoken.google.com/{self._project_id}"
        if claims.get("iss") != expected_issuer or claims.get("aud") != self._project_id:
            raise ValueError("Identity Platform issuer or audience mismatch")
        if not isinstance(claims.get("sub"), str) or not claims["sub"]:
            raise ValueError("Identity Platform subject missing")
        return claims
