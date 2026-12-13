"""Dependências FastAPI para autenticação e autorização"""
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional

from .security import decode_access_token
from .config import CLIENTI_DIR, UPLOAD_DIR

# Security scheme
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    """
    Obtém usuário atual do token JWT.
    Retorna user_id ou lança 401.
    """
    token = credentials.credentials
    payload = decode_access_token(token)
    
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user_id


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[str]:
    """
    Obtém usuário atual se autenticado, retorna None caso contrário.
    """
    if credentials is None:
        return None
    
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None


async def require_admin(
    current_user: str = Depends(get_current_user)
) -> str:
    """
    Requer usuário admin.
    Para MVP, aceita qualquer usuário autenticado.
    Em produção, verificar role no banco.
    """
    # TODO: Implementar verificação de role quando houver banco de dados
    return current_user


async def require_commercialista(
    current_user: str = Depends(get_current_user)
) -> str:
    """
    Requer usuário commercialista ou admin.
    Para MVP, aceita qualquer usuário autenticado.
    """
    # TODO: Implementar verificação de role quando houver banco de dados
    return current_user
