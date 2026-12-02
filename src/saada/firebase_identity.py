"""Optional Firebase Identity Platform token verifier using Application Default Credentials."""
class FirebaseIdentityVerifier:
    def __init__(self, project_id):
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("google_cloud_project_id_required")
        try:
            import firebase_admin
            from firebase_admin import auth
        except ImportError as exc:
            raise RuntimeError("install requirements-identity.txt to enable Firebase identity") from exc
        try:
            self.app = firebase_admin.get_app()
        except ValueError:
            self.app = firebase_admin.initialize_app(options={"projectId": project_id})
        self._auth = auth
        self.project_id = project_id

    def verify(self, token):
        claims = self._auth.verify_id_token(token, app=self.app, check_revoked=True)
        expected_issuer = "https://securetoken.google.com/" + self.project_id
        if claims.get("iss") != expected_issuer or claims.get("aud") != self.project_id:
            raise ValueError("identity_project_mismatch")
        if not isinstance(claims.get("sub"), str) or not claims["sub"]:
            raise ValueError("identity_subject_missing")
        return claims
