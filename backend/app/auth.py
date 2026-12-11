import base64
from functools import lru_cache

import jwt
from fastapi import HTTPException, Request
from jwt import PyJWKClient

from .config import CLERK_PUBLISHABLE_KEY, APP_ORIGIN


def _clerk_domain() -> str:
    key = CLERK_PUBLISHABLE_KEY
    prefix = "pk_test_" if key.startswith("pk_test_") else "pk_live_" if key.startswith("pk_live_") else ""
    if not prefix:
        raise RuntimeError("CLERK_PUBLISHABLE_KEY is missing or invalid.")
    encoded = key[len(prefix):].rstrip("$")
    try:
        domain = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8")
    except Exception as exc:
        raise RuntimeError("Could not read the Clerk domain from the publishable key.") from exc
    if not domain or "/" in domain or ":" in domain:
        raise RuntimeError("The Clerk publishable key contains an invalid domain.")
    return domain


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    return PyJWKClient(f"https://{_clerk_domain()}/.well-known/jwks.json", cache_keys=True)


def get_current_user(request: Request) -> str:
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Sign in to access your freelancer workspace.")

    try:
        domain = _clerk_domain()
        signing_key = _jwks_client().get_signing_key_from_jwt(token.strip())
        claims = jwt.decode(
            token.strip(),
            signing_key.key,
            algorithms=["RS256"],
            issuer=f"https://{domain}",
            options={"require": ["exp", "iat", "sub"]},
            leeway=5,
        )
        authorized_party = claims.get("azp")
        allowed_origins = {
            origin for origin in (APP_ORIGIN, str(request.base_url).rstrip("/"))
            if origin
        }
        if authorized_party and authorized_party not in allowed_origins:
            raise HTTPException(status_code=401, detail="This sign-in session is not authorized for this site.")
        user_id = claims.get("sub")
        if not isinstance(user_id, str) or not user_id.startswith("user_"):
            raise HTTPException(status_code=401, detail="Invalid Clerk user session.")
        return user_id
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Your sign-in session is invalid or expired. Please sign in again.") from exc
