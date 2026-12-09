import datetime
import json
import os
import uuid
from typing import Optional

from urllib.parse import urlparse

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
import webauthn
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    PublicKeyCredentialType,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from database import SessionLocal
from models import AuthChallenge, PasskeyCredential, User

# Security and WebAuthn Configuration
RP_ID = os.getenv("WEBAUTHN_RP_ID", "localhost").strip()
RP_NAME = os.getenv("WEBAUTHN_RP_NAME", "StudentBase").strip()
DEFAULT_DEV_SECRET = "studentbase_super_secure_passkey_jwt_secret_key_2026"
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "").strip()
if not JWT_SECRET_KEY:
    import warnings
    warnings.warn(
        "ALERTA DE SEGURIDAD: JWT_SECRET_KEY no está configurada en el entorno. "
        "Usando clave de desarrollo predeterminada. Configura JWT_SECRET_KEY en tu .env para producción.",
        RuntimeWarning,
    )
    JWT_SECRET_KEY = DEFAULT_DEV_SECRET

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_DAYS = int(os.getenv("JWT_EXPIRATION_DAYS", "14"))

# Compute allowed origins for WebAuthn response verification
_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://studentbase.shop",
    "https://www.studentbase.shop",
    "https://api.studentbase.shop",
    "https://victorious-sky-046a3250f.4.azurestaticapps.net",
    "https://kind-sand-00cd0380f.4.azurestaticapps.net",
    "https://wonderful-river-0c5d6dd0f.5.azurestaticapps.net",
    "https://nice-mushroom-030a4a60f.4.azurestaticapps.net",
]
_env_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
EXPECTED_ORIGINS = list(dict.fromkeys(_default_origins + _env_origins))


def resolve_rp_id_and_origins(client_origin: Optional[str] = None) -> tuple[str, list[str]]:
    """Dynamically resolves RP ID and validates allowed expected origins against whitelist."""
    allowed_list = list(EXPECTED_ORIGINS)
    if not client_origin:
        return RP_ID, allowed_list

    clean_origin = client_origin.strip().rstrip("/")
    parsed = urlparse(clean_origin)
    hostname = (parsed.hostname or "localhost").lower()

    if hostname in ("localhost", "127.0.0.1"):
        effective_rp_id = "localhost"
    elif hostname.endswith(".azurestaticapps.net"):
        effective_rp_id = hostname
        # Solo agregamos a la lista si es un subdominio válido de Azure Static Web Apps del proyecto
        if clean_origin not in allowed_list and (
            hostname.endswith("azurestaticapps.net") and ("sky" in hostname or "sand" in hostname)
        ):
            allowed_list.append(clean_origin)
    elif "studentbase.shop" in hostname:
        effective_rp_id = "studentbase.shop"
    else:
        effective_rp_id = os.getenv("WEBAUTHN_RP_ID", RP_ID)

    # Nota de seguridad: No se agregan orígenes desconocidos o arbitrarios a allowed_list
    return effective_rp_id, allowed_list

security_bearer = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_access_token(user_id: str, email: str) -> str:
    """Generates a signed JWT session token valid for JWT_EXPIRATION_DAYS."""
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + datetime.timedelta(days=JWT_EXPIRATION_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """Decodes and validates a JWT session token."""
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def store_challenge(
    db: Session,
    challenge_str: str,
    challenge_type: str,
    email: Optional[str] = None,
    user_id: Optional[str] = None,
    expires_in_minutes: int = 5,
):
    """Saves a temporary challenge to prevent replay attacks during WebAuthn ceremonies."""
    # Clean up expired challenges
    now = datetime.datetime.utcnow()
    db.query(AuthChallenge).filter(AuthChallenge.expires_at < now).delete(synchronize_session=False)

    expires_at = now + datetime.timedelta(minutes=expires_in_minutes)
    record = AuthChallenge(
        challenge=challenge_str,
        email=email.strip().lower() if email else None,
        user_id=user_id,
        challenge_type=challenge_type,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()


def consume_challenge(
    db: Session,
    challenge_type: str,
    email: Optional[str] = None,
    client_challenge_str: Optional[str] = None,
) -> str:
    """Verifies that an unexpired challenge exists for this ceremony and deletes it."""
    now = datetime.datetime.utcnow()
    query = db.query(AuthChallenge).filter(
        AuthChallenge.challenge_type == challenge_type,
        AuthChallenge.expires_at >= now,
    )

    if client_challenge_str:
        query = query.filter(AuthChallenge.challenge == client_challenge_str)
    elif email:
        query = query.filter(AuthChallenge.email == email.strip().lower()).order_by(AuthChallenge.id.desc())
    else:
        query = query.order_by(AuthChallenge.id.desc())

    challenge_record = query.first()
    if not challenge_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El desafío criptográfico de WebAuthn ha expirado o es inválido. Inténtalo de nuevo.",
        )

    challenge_str = challenge_record.challenge
    db.delete(challenge_record)
    db.commit()
    return challenge_str


def generate_passkey_registration_options(
    db: Session,
    email: str,
    display_name: Optional[str] = None,
    client_origin: Optional[str] = None,
) -> dict:
    """Generates options for navigator.credentials.create() (Registration Ceremony)."""
    effective_rp_id, _ = resolve_rp_id_and_origins(client_origin)
    clean_email = email.strip().lower()
    user = db.query(User).filter(User.email == clean_email).first()

    if not user:
        clean_name = (display_name or clean_email.split("@")[0]).strip()
        user = User(
            id=str(uuid.uuid4()),
            email=clean_email,
            display_name=clean_name,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    # Exclude credentials already registered for this user
    exclude_credentials = [
        PublicKeyCredentialDescriptor(
            id=base64url_to_bytes(cred.credential_id),
            type=PublicKeyCredentialType.PUBLIC_KEY,
        )
        for cred in user.credentials
    ]

    options = webauthn.generate_registration_options(
        rp_id=effective_rp_id,
        rp_name=RP_NAME,
        user_id=user.id.encode("utf-8"),
        user_name=user.email,
        user_display_name=user.display_name,
        exclude_credentials=exclude_credentials,
        authenticator_selection=AuthenticatorSelectionCriteria(
            user_verification=UserVerificationRequirement.PREFERRED,
            resident_key=ResidentKeyRequirement.REQUIRED,
        ),
    )

    challenge_str = bytes_to_base64url(options.challenge)
    store_challenge(
        db=db,
        challenge_str=challenge_str,
        challenge_type="registration",
        email=clean_email,
        user_id=user.id,
    )

    return json.loads(webauthn.options_to_json(options))


def verify_passkey_registration(
    db: Session,
    email: str,
    credential_data: dict,
    device_name: Optional[str] = None,
    display_name: Optional[str] = None,
    client_origin: Optional[str] = None,
) -> User:
    """Verifies the signed credential from client and saves the Passkey public key."""
    effective_rp_id, allowed_origins = resolve_rp_id_and_origins(client_origin)
    clean_email = email.strip().lower()
    user = db.query(User).filter(User.email == clean_email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado para registrar credencial.",
        )

    # Verify and consume challenge
    expected_challenge_str = consume_challenge(db, challenge_type="registration", email=clean_email)
    expected_challenge_bytes = base64url_to_bytes(expected_challenge_str)

    try:
        verified_reg = webauthn.verify_registration_response(
            credential=credential_data,
            expected_challenge=expected_challenge_bytes,
            expected_rp_id=effective_rp_id,
            expected_origin=allowed_origins,
            require_user_verification=False,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error validando la credencial del Passkey: {e}",
        )

    cred_id_str = bytes_to_base64url(verified_reg.credential_id)
    public_key_str = bytes_to_base64url(verified_reg.credential_public_key)

    # Check if credential already registered
    existing_cred = db.query(PasskeyCredential).filter(PasskeyCredential.credential_id == cred_id_str).first()
    if existing_cred:
        existing_cred.sign_count = verified_reg.sign_count
        existing_cred.last_used_at = datetime.datetime.utcnow()
    else:
        # Transports from client data if present
        transports_list = credential_data.get("response", {}).get("transports", [])
        transports_str = ",".join(transports_list) if isinstance(transports_list, list) else None

        new_cred = PasskeyCredential(
            user_id=user.id,
            credential_id=cred_id_str,
            public_key=public_key_str,
            sign_count=verified_reg.sign_count,
            device_name=device_name or "Teléfono / Dispositivo",
            transports=transports_str,
            aaguid=str(verified_reg.aaguid) if verified_reg.aaguid else None,
            created_at=datetime.datetime.utcnow(),
            last_used_at=datetime.datetime.utcnow(),
        )
        db.add(new_cred)

    if display_name and display_name.strip():
        user.display_name = display_name.strip()

    db.commit()
    db.refresh(user)
    return user


def generate_passkey_login_options(
    db: Session,
    email: Optional[str] = None,
    client_origin: Optional[str] = None,
) -> dict:
    """Generates options for navigator.credentials.get() (Authentication Ceremony)."""
    effective_rp_id, _ = resolve_rp_id_and_origins(client_origin)
    allow_credentials = []
    clean_email = email.strip().lower() if email else None

    if clean_email:
        user = db.query(User).filter(User.email == clean_email).first()
        if user and user.credentials:
            for cred in user.credentials:
                transports = None
                if cred.transports:
                    parsed = []
                    for t in cred.transports.split(","):
                        try:
                            parsed.append(AuthenticatorTransport(t.strip().lower()))
                        except ValueError:
                            pass
                    if parsed:
                        transports = parsed
                allow_credentials.append(
                    PublicKeyCredentialDescriptor(
                        id=base64url_to_bytes(cred.credential_id),
                        type=PublicKeyCredentialType.PUBLIC_KEY,
                        transports=transports,
                    )
                )

    options = webauthn.generate_authentication_options(
        rp_id=effective_rp_id,
        allow_credentials=allow_credentials if allow_credentials else None,
        user_verification=UserVerificationRequirement.PREFERRED,
    )

    challenge_str = bytes_to_base64url(options.challenge)
    store_challenge(
        db=db,
        challenge_str=challenge_str,
        challenge_type="authentication",
        email=clean_email,
    )

    return json.loads(webauthn.options_to_json(options))


def verify_passkey_login(
    db: Session,
    credential_data: dict,
    email: Optional[str] = None,
    client_origin: Optional[str] = None,
) -> User:
    """Verifies cryptographic assertion response from phone/device and authenticates user."""
    effective_rp_id, allowed_origins = resolve_rp_id_and_origins(client_origin)
    cred_raw_id = credential_data.get("id") or credential_data.get("rawId")
    if not cred_raw_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Falta el identificador de la credencial en la solicitud.",
        )

    # Find the registered credential
    stored_cred = db.query(PasskeyCredential).filter(PasskeyCredential.credential_id == cred_raw_id).first()
    if not stored_cred:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Esta llave biométrica o Passkey no está registrada en el sistema.",
        )

    user = stored_cred.user
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta asociada a este Passkey está deshabilitada.",
        )

    # Verify and consume challenge
    expected_challenge_str = consume_challenge(
        db,
        challenge_type="authentication",
        email=email.strip().lower() if email else None,
    )
    expected_challenge_bytes = base64url_to_bytes(expected_challenge_str)

    try:
        verified_auth = webauthn.verify_authentication_response(
            credential=credential_data,
            expected_challenge=expected_challenge_bytes,
            expected_rp_id=effective_rp_id,
            expected_origin=allowed_origins,
            credential_public_key=base64url_to_bytes(stored_cred.public_key),
            credential_current_sign_count=stored_cred.sign_count,
            require_user_verification=False,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Fallo en la verificación criptográfica del Passkey: {e}",
        )

    # Update sign count to detect cloned credentials
    stored_cred.sign_count = verified_auth.new_sign_count
    stored_cred.last_used_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(user)

    return user


async def get_current_user_optional(
    request: Request,
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Retrieves current authenticated user from Bearer JWT or Authorization header if provided."""
    token = None
    if auth and auth.credentials:
        token = auth.credentials
    else:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return None

    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None

    user_id = payload["sub"]
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    return user


async def get_current_user(
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> User:
    """Enforces authentication; raises 401 if user is not authenticated."""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticación requerida. Por favor inicia sesión con tu Passkey.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return current_user
