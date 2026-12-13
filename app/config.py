"""Configuração de segurança e variáveis de ambiente"""
import os
from pathlib import Path

# JWT Configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY não configurada. "
        "Defina a variável de ambiente JWT_SECRET_KEY com uma chave segura."
    )
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# CORS Configuration
ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000"
).split(",")

# File Upload Configuration
UPLOAD_MAX_SIZE_MB = int(os.getenv("UPLOAD_MAX_SIZE_MB", "10"))
ALLOWED_FILE_TYPES = os.getenv(
    "ALLOWED_FILE_TYPES",
    ".pdf,.xlsx,.xls,.txt,.md,.csv"
).split(",")

# Paths
BASE_DIR = Path(__file__).parent.parent
CLIENTI_DIR = Path(os.getenv("CLIENTI_DIR", str(BASE_DIR / "clienti")))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
UPLOAD_DIR.mkdir(exist_ok=True)

# Audit Log
AUDIT_LOG_LEVEL = os.getenv("AUDIT_LOG_LEVEL", "INFO")

# Cookie Configuration
COOKIE_NAME = "access_token"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"  # true em produção (HTTPS)
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")  # lax, strict, none
COOKIE_MAX_AGE = JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60  # em segundos

# Production check
IS_PRODUCTION = os.getenv("ENVIRONMENT", "development").lower() == "production"

# Validate production security settings
if IS_PRODUCTION:
    if not COOKIE_SECURE:
        raise RuntimeError(
            "COOKIE_SECURE deve ser true em produção (HTTPS obrigatório). "
            "Defina COOKIE_SECURE=true no arquivo .env"
        )
    if COOKIE_SAMESITE == "none":
        raise RuntimeError(
            "COOKIE_SAMESITE=none requer COOKIE_SECURE=true e SameSite=None "
            "deve ser usado com cuidado. Considere 'strict' ou 'lax'."
        )

# CSRF Configuration
CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
