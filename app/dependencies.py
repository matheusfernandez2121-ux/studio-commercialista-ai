"""Dependências FastAPI para autenticação e autorização"""
from fastapi import Depends, HTTPException, status, Request, Response
from typing import Optional
import json

from .security import decode_access_token, is_token_blacklisted, verify_csrf_token
from .config import CLIENTI_DIR, UPLOAD_DIR, COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME

# Database de usuários (será preenchido pelo web_app.py)
USERS = {}


async def get_current_user(
    request: Request
) -> str:
    """
    Obtém usuário atual do cookie HttpOnly.
    Retorna user_id ou lança 401.
    """
    token = request.cookies.get(COOKIE_NAME)
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não autenticado",
            headers={"WWW-Authenticate": "Cookie"},
        )
    
    # Verificar blacklist
    if is_token_blacklisted(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
            headers={"WWW-Authenticate": "Cookie"},
        )
    
    payload = decode_access_token(token)
    
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
            headers={"WWW-Authenticate": "Cookie"},
        )
    
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
            headers={"WWW-Authenticate": "Cookie"},
        )
    
    return user_id


async def get_current_user_optional(
    request: Request
) -> Optional[str]:
    """
    Obtém usuário atual se autenticado, retorna None caso contrário.
    """
    try:
        return await get_current_user(request)
    except HTTPException:
        return None


async def verify_csrf(
    request: Request,
    role_check=None
) -> str:
    """
    Verifica autenticação, CSRF e role.
    role_check: função que retorna user_id se autorizado, ou lança exceção
    """
    # Primeiro verificar autenticação
    current_user = await get_current_user(request)
    
    # Verificar role se especificado
    if role_check:
        current_user = await role_check(request)
    
    # Verificar CSRF token
    csrf_token = request.headers.get(CSRF_HEADER_NAME)
    
    if not csrf_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token ausente",
        )
    
    # Obter CSRF token do cookie
    stored_csrf = request.cookies.get(CSRF_COOKIE_NAME)
    
    if not stored_csrf:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF cookie ausente",
        )
    
    # Verificar se tokens correspondem
    if not verify_csrf_token(csrf_token, stored_csrf):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token inválido",
        )
    
    return current_user


async def require_admin(
    request: Request
) -> str:
    """
    Requer usuário admin.
    """
    current_user = await get_current_user(request)
    user = USERS.get(current_user)
    
    if not user or user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado: requer permissão de admin",
        )
    
    return current_user


async def require_commercialista(
    request: Request
) -> str:
    """
    Requer usuário commercialista ou admin.
    """
    current_user = await get_current_user(request)
    user = USERS.get(current_user)
    
    if not user or user["role"] not in ["admin", "commercialista"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado: requer permissão de commercialista ou admin",
        )
    
    return current_user
