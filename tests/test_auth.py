"""Testes de autenticação e autorização"""
import pytest
from fastapi.testclient import TestClient
from web_app import app
from app.security import create_access_token, get_password_hash, verify_password, blacklist_token, TOKEN_BLACKLIST, LOGIN_ATTEMPTS
from app.config import COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME

client = TestClient(app)


class TestAuthentication:
    """Testes de autenticação"""
    
    @pytest.fixture(autouse=True)
    def clear_cookies(self):
        """Limpa cookies e rate limit antes de cada teste"""
        client.cookies.clear()
        LOGIN_ATTEMPTS.clear()  # Limpar rate limiting
        yield
        client.cookies.clear()
        LOGIN_ATTEMPTS.clear()
    
    def test_login_success(self):
        """Testa login com credenciais válidas"""
        response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin_test_pass"
        })
        assert response.status_code == 200
        data = response.json()
        assert "user" in data
        assert "csrf_token" in data
        assert data["user"]["username"] == "admin"
        
        # Verificar cookies foram setados
        assert COOKIE_NAME in response.cookies
        assert CSRF_COOKIE_NAME in response.cookies
    
    def test_login_invalid_credentials(self):
        """Testa login com credenciais inválidas"""
        response = client.post("/auth/login", json={
            "username": "admin",
            "password": "wrong_password"
        })
        assert response.status_code == 401
    
    def test_login_missing_fields(self):
        """Testa login sem campos obrigatórios"""
        response = client.post("/auth/login", json={})
        assert response.status_code == 400
    
    def test_get_current_user_requires_auth(self):
        """Testa que endpoint protegido requer autenticação"""
        response = client.get("/auth/me")
        assert response.status_code == 401
    
    def test_get_current_user_with_valid_cookie(self):
        """Testa acesso com cookie válido"""
        # Login primeiro
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin_test_pass"
        })
        assert login_response.status_code == 200
        
        # Usar cookie automaticamente (TestClient mantém cookies)
        response = client.get("/auth/me")
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "admin"
    
    def test_get_current_user_with_invalid_cookie(self):
        """Testa acesso com cookie inválido"""
        # Definir cookie inválido manualmente
        client.cookies.set(COOKIE_NAME, "invalid_token")
        response = client.get("/auth/me")
        assert response.status_code == 401
        client.cookies.clear()
    
    def test_logout(self):
        """Testa logout"""
        # Login first
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin_test_pass"
        })
        assert login_response.status_code == 200
        
        # Logout
        response = client.post("/auth/logout")
        assert response.status_code == 200
        
        # Verificar que token foi invalidado (blacklist)
        token = login_response.cookies.get(COOKIE_NAME)
        assert token in TOKEN_BLACKLIST
        
        # Tentar acessar endpoint protegido deve falhar
        response = client.get("/auth/me")
        assert response.status_code == 401
    
    def test_csrf_protection(self):
        """Testa proteção CSRF"""
        # Login primeiro
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin_test_pass"
        })
        assert login_response.status_code == 200
        csrf_token = login_response.json()["csrf_token"]
        
        # POST sem CSRF token deve falhar
        response = client.post("/create-client", json={"client_name": "Test"})
        assert response.status_code in [401, 403]
        
        # POST com CSRF token deve passar pela verificação de CSRF
        # (pode falhar por outros motivos como cliente já existir)
        response = client.post(
            "/create-client",
            json={"client_name": "TESTE_Client_CSRF"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Não deve ser 403 (CSRF error), pode ser 200 ou 400
        assert response.status_code != 403


class TestPasswordHashing:
    """Testes de hashing de senha"""
    
    def test_password_hash_and_verify(self):
        """Testa hashing e verificação de senha"""
        password = "test_password_123"
        hashed = get_password_hash(password)
        
        assert verify_password(password, hashed)
        assert not verify_password("wrong_password", hashed)
    
    def test_different_hashes_for_same_password(self):
        """Testa que mesmo senha gera hashes diferentes (salt)"""
        password = "test_password"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        assert hash1 != hash2  # Diferentes devido ao salt
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)
