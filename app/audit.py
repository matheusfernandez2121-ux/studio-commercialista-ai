"""Middleware de audit log para rastreamento de ações"""
import logging
from datetime import datetime
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from .config import AUDIT_LOG_LEVEL

# Configurar logger
logging.basicConfig(
    level=getattr(logging, AUDIT_LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
audit_logger = logging.getLogger("audit")


class AuditMiddleware(BaseHTTPMiddleware):
    """
    Middleware para logar ações sensíveis.
    NÃO registra conteúdo confidencial dos documentos.
    """
    
    # Endpoints que devem ser logados
    LOGGED_ENDPOINTS = {
        "/upload",
        "/upload-client-doc",
        "/delete-client",
        "/rename-client",
        "/create-client",
        "/delete-doc",
        "/chat",
        "/load-clients",
        "/test-network-path",
        "/set-network-path"
    }
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Processa request e loga se necessário"""
        start_time = datetime.utcnow()
        
        # Executar request
        response = await call_next(request)
        
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        # Verificar se deve logar
        path = request.url.path
        should_log = any(path.startswith(endpoint) for endpoint in self.LOGGED_ENDPOINTS)
        
        if should_log:
            # Obter usuário da request (se autenticado)
            user_id = getattr(request.state, "user_id", "anonymous")
            
            # Obter IP do cliente
            client_ip = request.client.host if request.client else "unknown"
            
            # Log sem conteúdo confidencial
            audit_logger.info(
                "AUDIT: user=%s method=%s path=%s status=%s ip=%s duration=%.3fs",
                user_id,
                request.method,
                path,
                response.status_code,
                client_ip,
                duration
            )
        
        return response
