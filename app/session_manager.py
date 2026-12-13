"""Gerenciador de sessões para isolamento de contexto"""
import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from chat import DocumentChat
from app.config import CLIENTI_DIR, UPLOAD_DIR


class Session:
    """Representa uma sessão de usuário"""
    def __init__(self, user_id: str, client_id: Optional[str] = None):
        self.session_id = str(uuid.uuid4())
        self.user_id = user_id
        self.client_id = client_id
        self.chat = DocumentChat(
            clienti_dir=str(CLIENTI_DIR),
            upload_dir=str(UPLOAD_DIR)
        )
        self.created_at = datetime.utcnow()
        self.last_activity = datetime.utcnow()
    
    def update_activity(self):
        """Atualiza timestamp de última atividade"""
        self.last_activity = datetime.utcnow()
    
    def clear_context(self):
        """Limpa contexto do chat"""
        self.chat.document_context = ""
        self.chat.conversation_history = []


class SessionManager:
    """Gerencia sessões de usuários para isolamento de contexto"""
    
    def __init__(self, session_timeout_minutes: int = 30):
        self.sessions: Dict[str, Session] = {}
        self.session_timeout = timedelta(minutes=session_timeout_minutes)
    
    def create_session(
        self,
        user_id: str,
        client_id: Optional[str] = None
    ) -> Session:
        """Cria nova sessão"""
        session = Session(user_id, client_id)
        self.sessions[session.session_id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[Session]:
        """Obtém sessão por ID"""
        session = self.sessions.get(session_id)
        if session is None:
            return None
        
        # Verifica timeout
        if datetime.utcnow() - session.last_activity > self.session_timeout:
            self.remove_session(session_id)
            return None
        
        session.update_activity()
        return session
    
    def get_session_by_user(self, user_id: str) -> Optional[Session]:
        """Obtém sessão mais recente do usuário"""
        user_sessions = [
            s for s in self.sessions.values()
            if s.user_id == user_id
        ]
        if not user_sessions:
            return None
        
        # Retorna a sessão mais recente
        return max(user_sessions, key=lambda s: s.last_activity)
    
    def remove_session(self, session_id: str):
        """Remove sessão"""
        if session_id in self.sessions:
            del self.sessions[session_id]
    
    def clear_context(self, session_id: str):
        """Limpa contexto de uma sessão específica"""
        session = self.get_session(session_id)
        if session:
            session.clear_context()
    
    def switch_client(self, session_id: str, client_id: Optional[str]):
        """Troca cliente e limpa contexto"""
        session = self.get_session(session_id)
        if session:
            session.client_id = client_id
            session.clear_context()
    
    def cleanup_expired_sessions(self):
        """Remove sessões expiradas"""
        now = datetime.utcnow()
        expired = [
            session_id for session_id, session in self.sessions.items()
            if now - session.last_activity > self.session_timeout
        ]
        for session_id in expired:
            self.remove_session(session_id)
