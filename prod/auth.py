"""Real login by secret token. API_TOKENS="longrandomtoken:bidipta,other:asha"."""
import secrets
from fastapi import Header, HTTPException
from .settings import env


def current_user(authorization: str = Header("")) -> str:
    given = authorization.removeprefix("Bearer ").strip()
    for pair in env("API_TOKENS").split(","):
        token, _, user = pair.strip().partition(":")
        if token and user and secrets.compare_digest(given.encode(), token.encode()):
            return user
    raise HTTPException(401, "Missing or wrong token")
