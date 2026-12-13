"""Funções de segurança e utilitários"""
import os
import uuid
import secrets
from pathlib import Path
from typing import Optional
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import JWT_SECRET_KEY, JWT_ALGORITHM, JWT_ACCESS_TOKEN_EXPIRE_MINUTES

# Password hashing
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# JWT
ACCESS_TOKEN_EXPIRE_MINUTES = JWT_ACCESS_TOKEN_EXPIRE_MINUTES

# Token blacklist (em memória para MVP, usar Redis em produção)
TOKEN_BLACKLIST = set()

# Rate limiting (em memória para MVP, usar Redis em produção)
LOGIN_ATTEMPTS = {}  # ip -> [timestamp, ...]
LOGIN_MAX_ATTEMPTS = 5  # máximo de tentativas
LOGIN_WINDOW_SECONDS = 300  # 5 minutos


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica senha contra hash"""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Gera hash da senha"""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Cria token JWT"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    """Decodifica token JWT"""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
        return None


def is_token_blacklisted(token: str) -> bool:
    """Verifica se token está na blacklist"""
    return token in TOKEN_BLACKLIST


def blacklist_token(token: str):
    """Adiciona token à blacklist"""
    TOKEN_BLACKLIST.add(token)


def generate_csrf_token() -> str:
    """Gera token CSRF seguro"""
    return secrets.token_urlsafe(32)


def verify_csrf_token(token: str, stored_token: str) -> bool:
    """Verifica token CSRF"""
    return secrets.compare_digest(token, stored_token)


def check_rate_limit(ip: str) -> bool:
    """
    Verifica se IP excedeu limite de tentativas de login.
    Retorna True se permitido, False se bloqueado.
    """
    now = datetime.now(timezone.utc)
    
    # Limpar tentativas antigas
    if ip in LOGIN_ATTEMPTS:
        LOGIN_ATTEMPTS[ip] = [
            ts for ts in LOGIN_ATTEMPTS[ip]
            if (now - ts).total_seconds() < LOGIN_WINDOW_SECONDS
        ]
    else:
        LOGIN_ATTEMPTS[ip] = []
    
    # Verificar limite
    if len(LOGIN_ATTEMPTS[ip]) >= LOGIN_MAX_ATTEMPTS:
        return False
    
    # Adicionar tentativa
    LOGIN_ATTEMPTS[ip].append(now)
    return True


def reset_rate_limit(ip: str):
    """Reseta tentativas de login para um IP"""
    if ip in LOGIN_ATTEMPTS:
        del LOGIN_ATTEMPTS[ip]


def sanitize_filename(filename: str) -> str:
    """
    Sanitiza nome de arquivo para uso seguro.
    Remove caracteres perigosos e limita tamanho.
    """
    if not filename:
        return "unnamed_file"
    
    # Remove path separators
    filename = filename.replace("/", "_").replace("\\", "_")
    
    # Remove caracteres perigosos
    dangerous_chars = ['..', '::', '$', '`', ';', '&', '|', '<', '>', '"', "'", '(', ')', '[', ']']
    for char in dangerous_chars:
        filename = filename.replace(char, '_')
    
    # Substituir espaços por underscore
    filename = filename.replace(" ", "_")
    
    # Remover caracteres de controle
    filename = "".join(char for char in filename if ord(char) >= 32)
    
    # Limita tamanho
    if len(filename) > 255:
        filename = filename[:255]
    
    return filename


def validate_file_path(file_path: Path, allowed_dir: Path) -> Path:
    """
    Valida se o caminho está dentro do diretório permitido.
    Retorna Path seguro ou lança exceção.
    """
    try:
        resolved_path = file_path.resolve()
        allowed_dir_resolved = allowed_dir.resolve()
        
        # Verifica se o caminho resolvido está dentro do diretório permitido
        if not str(resolved_path).startswith(str(allowed_dir_resolved)):
            raise ValueError("Acesso negado: caminho fora do diretório permitido")
        
        return resolved_path
    except Exception as e:
        raise ValueError(f"Erro ao validar caminho: {e}")


def generate_safe_filename(original_filename: str) -> str:
    """Gera nome de arquivo seguro com UUID"""
    safe_name = sanitize_filename(original_filename)
    file_id = str(uuid.uuid4())[:8]
    # Remover espaços do nome final
    safe_name = safe_name.replace(" ", "_")
    return f"{file_id}_{safe_name}"
