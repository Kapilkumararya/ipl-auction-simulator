from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.models import User
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut


async def register_user(session: AsyncSession, data: RegisterRequest) -> TokenResponse:
    """Create a new user account and return a JWT token."""
    username_clean = data.username.strip()
    email_clean = data.email.strip().lower()

    existing = await session.execute(
        select(User).where(or_(User.username == username_clean, User.email == email_clean))
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already registered",
        )

    user = User(
        username=username_clean,
        email=email_clean,
        password_hash=hash_password(data.password),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    token = create_access_token(subject=user.id, extra_claims={"username": user.username})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


async def authenticate_user(session: AsyncSession, data: LoginRequest) -> TokenResponse:
    """Authenticate an existing user by username or email and return a JWT token."""
    identifier = data.username_or_email.strip()
    result = await session.execute(
        select(User).where(
            or_(User.username == identifier, User.email == identifier.lower())
        )
    )
    user = result.scalar_one_or_none()
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    token = create_access_token(subject=user.id, extra_claims={"username": user.username})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


async def get_user_by_id(session: AsyncSession, user_id: int) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()
