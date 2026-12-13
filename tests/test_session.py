"""Testes de isolamento de sessão e contexto"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from app.session_manager import SessionManager


class TestSessionManager:
    """Testes de gerenciador de sessões"""
    
    def test_create_session(self):
        """Testa criação de sessão"""
        manager = SessionManager()
        session = manager.create_session("user1", "client1")
        
        assert session.user_id == "user1"
        assert session.client_id == "client1"
        assert session.session_id is not None
    
    def test_get_session(self):
        """Testa obtenção de sessão"""
        manager = SessionManager()
        session = manager.create_session("user1", "client1")
        
        retrieved = manager.get_session(session.session_id)
        assert retrieved is not None
        assert retrieved.session_id == session.session_id
    
    def test_get_session_by_user(self):
        """Testa obtenção de sessão por usuário"""
        manager = SessionManager()
        session = manager.create_session("user1", "client1")
        
        retrieved = manager.get_session_by_user("user1")
        assert retrieved is not None
        assert retrieved.user_id == "user1"
    
    def test_sessions_are_isolated(self):
        """Testa que sessões de diferentes usuários são isoladas"""
        manager = SessionManager()
        
        session1 = manager.create_session("user1", "client1")
        session2 = manager.create_session("user2", "client2")
        
        # Carregar contexto na sessão 1
        session1.chat.document_context = "Contexto do cliente 1"
        session1.chat.conversation_history = [{"role": "user", "content": "test"}]
        
        # Verificar que sessão 2 não tem contexto
        assert session2.chat.document_context == ""
        assert session2.chat.conversation_history == []
    
    def test_clear_context(self):
        """Testa limpeza de contexto"""
        manager = SessionManager()
        session = manager.create_session("user1", "client1")
        
        # Adicionar contexto
        session.chat.document_context = "Test context"
        session.chat.conversation_history = [{"role": "user", "content": "test"}]
        
        # Limpar
        manager.clear_context(session.session_id)
        
        # Verificar que foi limpo
        assert session.chat.document_context == ""
        assert session.chat.conversation_history == []
    
    def test_switch_client_clears_context(self):
        """Testa que trocar de cliente limpa contexto"""
        manager = SessionManager()
        session = manager.create_session("user1", "client1")
        
        # Adicionar contexto
        session.chat.document_context = "Contexto cliente 1"
        
        # Trocar de cliente
        manager.switch_client(session.session_id, "client2")
        
        # Verificar que contexto foi limpo
        assert session.client_id == "client2"
        assert session.chat.document_context == ""
    
    def test_remove_session(self):
        """Testa remoção de sessão"""
        manager = SessionManager()
        session = manager.create_session("user1", "client1")
        
        manager.remove_session(session.session_id)
        
        retrieved = manager.get_session(session.session_id)
        assert retrieved is None
