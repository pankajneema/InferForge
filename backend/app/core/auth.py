from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

from app.core.config import settings
from app.core.supabase import get_supabase_client


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def verify_token(token: str) -> str:
    user_id: str | None = None

    if settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
                options={"verify_aud": False},
            )
            user_id = payload.get("sub")
        except JWTError:
            user_id = None

    if not user_id:
        try:
            supabase = get_supabase_client()
            response = supabase.auth.get_user(token)
            user = getattr(response, "user", None)
            user_id = getattr(user, "id", None)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            ) from exc

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user identifier.",
        )

    return user_id


async def get_current_user(token: str = Depends(oauth2_scheme)) -> str:
    return verify_token(token)
