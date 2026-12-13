"""Testes de autenticação e autorização"""
import pytest
from fastapi.testclient import TestClient
from web_app import app
from app.security import create_access_token, get_password_hash, verify_password

client = TestClient(app)


class TestAuthentication:
    """Testes de autenticação"""
    
    def test_login_success(self):
        """Testa login com credenciais válidas"""
        response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "token_type" in data
        assert data["user"]["username"] == "admin"
    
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
    
    def test_get_current_user_with_valid_token(self):
        """Testa acesso com token válido"""
        # Login primeiro
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        token = login_response.json()["access_token"]
        
        # Usar token
        response = client.get("/auth/me", headers={
            "Authorization": f"Bearer {token}"
        })
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "admin"
    
    def test_get_current_user_with_invalid_token(self):
        """Testa acesso com token inválido"""
        response = client.get("/auth/me", headers={
            "Authorization": "Bearer invalid_token"
        })
        assert response.status_code == 401
    
    def test_logout(self):
        """Testa logout"""
        # Login first
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        token = login_response.json()["access_token"]
        
        # Logout
        response = client.post("/auth/logout", headers={
            "Authorization": f"Bearer {token}"
        })
        assert response.status_code == 200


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
