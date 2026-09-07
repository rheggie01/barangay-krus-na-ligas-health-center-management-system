from datetime import datetime, timedelta, timezone
from fastapi import Response
from app.core.config import settings
from app.models.auth_session import AuthSession
from app.core.security import generate_refresh_token, hash_refresh_token
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_db,
)
from app.core.security import (
    create_access_token,
    hash_password,
)
from app.models.role import Role
from app.models.user import User
from app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
)
from app.services.auth_service import (
    authenticate_user,
)
from app.services.audit_log_service import (
    create_audit_log,
    get_request_ip,
)


router = APIRouter()


def _utcnow_naive() -> datetime:
    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


def _refresh_cookie_path() -> str:
    return f"{settings.API_V1_PREFIX.rstrip('/')}/auth"


def _set_refresh_cookie(
    response: Response,
    raw_token: str,
) -> None:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_token,
        max_age=(
            settings.REFRESH_SESSION_EXPIRE_HOURS
            * 60
            * 60
        ),
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        path=_refresh_cookie_path(),
    )


def _delete_refresh_cookie(
    response: Response,
) -> None:
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        path=_refresh_cookie_path(),
    )


def _get_session_from_cookie(
    request: Request,
    db: Session,
) -> AuthSession | None:
    raw_token = request.cookies.get(
        settings.REFRESH_COOKIE_NAME
    )

    if not raw_token:
        return None

    return db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash
            == hash_refresh_token(raw_token)
        )
    )


# =========================================================
# REGISTER
# =========================================================

@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    registration: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    # -----------------------------------------------------
    # NORMALIZE INPUT
    # -----------------------------------------------------

    username = (
        registration.username
        .strip()
    )

    email = (
        str(registration.email)
        .strip()
        .lower()
    )

    first_name = (
        registration.first_name
        .strip()
    )

    last_name = (
        registration.last_name
        .strip()
    )


    # -----------------------------------------------------
    # PASSWORD CONFIRMATION
    # -----------------------------------------------------

    if (
        registration.password
        != registration.confirm_password
    ):
        raise HTTPException(
            status_code=
                status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )


    # -----------------------------------------------------
    # USERNAME CHECK
    # -----------------------------------------------------

    existing_username = db.scalar(
        select(User).where(
            User.username == username
        )
    )

    if existing_username:
        raise HTTPException(
            status_code=
                status.HTTP_409_CONFLICT,
            detail=(
                "Username is already "
                "registered."
            ),
        )


    # -----------------------------------------------------
    # EMAIL CHECK
    # -----------------------------------------------------

    existing_email = db.scalar(
        select(User).where(
            User.email == email
        )
    )

    if existing_email:
        raise HTTPException(
            status_code=
                status.HTTP_409_CONFLICT,
            detail=(
                "Email address is already "
                "registered."
            ),
        )


    # -----------------------------------------------------
    # ROLE CHECK
    # -----------------------------------------------------

    role = db.scalar(
        select(Role).where(
            Role.name ==
            registration.role_name
        )
    )

    if not role:
        raise HTTPException(
            status_code=
                status.HTTP_400_BAD_REQUEST,
            detail=(
                "The selected role is not "
                "configured in the system."
            ),
        )


    # -----------------------------------------------------
    # CREATE USER
    #
    # Self-registered users start inactive.
    # An administrator must approve the account.
    # -----------------------------------------------------

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(
            registration.password
        ),
        first_name=first_name,
        last_name=last_name,

        account_status="PENDING",
        is_active=False,
    )


    # -----------------------------------------------------
    # ASSIGN ROLE
    # -----------------------------------------------------

    user.roles.append(
        role
    )


    # -----------------------------------------------------
    # SAVE USER
    # -----------------------------------------------------

    try:
        db.add(user)
        create_audit_log(
            db,
            action="REGISTER",
            module="authentication",
            record_id=None,
            subject_label_snapshot=(
                f"@{username}"
            ),
            description=(
                "User registration submitted "
                f"for username {username}."
            ),
            ip_address=get_request_ip(request),
        )
        db.commit()
        db.refresh(user)

    except Exception:
        db.rollback()
        raise


    # -----------------------------------------------------
    # RESPONSE
    # -----------------------------------------------------

    return RegisterResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        role=role.name,
        is_active=user.is_active,
        message=(
            "Registration submitted successfully. "
            "Your account is awaiting "
            "administrator approval."
        ),
    )


# =========================================================
# LOGIN
# =========================================================

@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    credentials: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    # -----------------------------------------------------
    # AUTHENTICATE USER
    # -----------------------------------------------------

    user = authenticate_user(
        db,
        credentials.username,
        credentials.password,
    )

    # -----------------------------------------------------
    # FAILED LOGIN
    # -----------------------------------------------------

    if not user:
        create_audit_log(
            db,
            action="LOGIN_FAILED",
            module="authentication",
            description=(
                "Failed login attempt for "
                f"username or email "
                f"{credentials.username.strip()}."
            ),
            ip_address=get_request_ip(request),
        )

        try:
            db.commit()
        except Exception:
            db.rollback()
            raise

        raise HTTPException(
            status_code=
                status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Invalid username or password, "
                "or the account has not yet "
                "been approved."
            ),
        )

    # -----------------------------------------------------
    # CREATE ACCESS TOKEN
    # -----------------------------------------------------

    access_token = create_access_token(
        subject=str(user.id)
    )

    # -----------------------------------------------------
    # CREATE REFRESH SESSION
    # -----------------------------------------------------

    refresh_token = generate_refresh_token()
    now = _utcnow_naive()

    auth_session = AuthSession(
        user_id=user.id,
        token_hash=hash_refresh_token(
            refresh_token
        ),
        expires_at=(
            now
            + timedelta(
                hours=
                    settings
                    .REFRESH_SESSION_EXPIRE_HOURS
            )
        ),
    )

    # -----------------------------------------------------
    # SAVE SESSION + AUDIT LOG
    # -----------------------------------------------------

    try:
        db.add(auth_session)

        create_audit_log(
            db,
            action="LOGIN_SUCCESS",
            module="authentication",
            user=user,
            record_id=user.id,
            description=(
                "User signed in successfully."
            ),
            ip_address=get_request_ip(request),
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    # -----------------------------------------------------
    # SET HTTPONLY REFRESH COOKIE
    # -----------------------------------------------------

    _set_refresh_cookie(
        response,
        refresh_token,
    )

    # -----------------------------------------------------
    # RESPONSE
    # -----------------------------------------------------

    return TokenResponse(
        access_token=access_token,
    )


# =========================================================
# REFRESH ACCESS TOKEN
# =========================================================

@router.post(
    "/refresh",
    response_model=TokenResponse,
)
def refresh_access_token(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    auth_session = _get_session_from_cookie(
        request,
        db,
    )
    now = _utcnow_naive()

    if (
        auth_session is None
        or auth_session.revoked_at is not None
        or auth_session.expires_at <= now
    ):
        _delete_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

    user = db.scalar(
        select(User).where(
            User.id == auth_session.user_id
        )
    )

    if (
        user is None
        or bool(getattr(user, "is_deleted", False))
        or not bool(getattr(user, "is_active", True))
        or getattr(user, "account_status", "ACTIVE") != "ACTIVE"
    ):
        auth_session.revoked_at = now
        db.commit()
        _delete_refresh_cookie(response)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer valid.",
        )

    auth_session.last_used_at = now
    db.commit()

    return TokenResponse(
        access_token=create_access_token(
            subject=str(user.id)
        )
    )


# =========================================================
# LOGOUT
# =========================================================

@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    auth_session = _get_session_from_cookie(
        request,
        db,
    )

    if (
        auth_session is not None
        and auth_session.revoked_at is None
    ):
        auth_session.revoked_at = _utcnow_naive()
        db.commit()

    _delete_refresh_cookie(response)

    return {
        "message": "Logged out successfully."
    }


# =========================================================
# CURRENT USER
# =========================================================

@router.get(
    "/me",
    response_model=CurrentUserResponse,
)
def get_me(
    current_user: User = Depends(
        get_current_user
    ),
):
    # -----------------------------------------------------
    # ROLES
    # -----------------------------------------------------

    roles = sorted({
        role.name
        for role in current_user.roles
    })


    # -----------------------------------------------------
    # PERMISSIONS
    # -----------------------------------------------------

    permissions = sorted({
        permission.code
        for role in current_user.roles
        for permission in role.permissions
    })


    # -----------------------------------------------------
    # RESPONSE
    # -----------------------------------------------------

    return CurrentUserResponse(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        is_active=current_user.is_active,
        roles=roles,
        permissions=permissions,
    )
