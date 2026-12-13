"""Testes de endpoints de clientes, documentos, uploads e chat"""
import pytest
from fastapi.testclient import TestClient
from web_app import app
from app.config import COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME

client = TestClient(app)


class TestClientEndpoints:
    """Testes de endpoints de clientes"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup e teardown para cada teste"""
        client.cookies.clear()
        yield
        client.cookies.clear()
    
    def login_as_admin(self):
        """Helper para login como admin"""
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        return login_response.json()["csrf_token"]
    
    def login_as_commercialista(self):
        """Helper para login como commercialista"""
        login_response = client.post("/auth/login", json={
            "username": "commercialista",
            "password": "test123"
        })
        return login_response.json()["csrf_token"]
    
    def test_clients_list_requires_auth(self):
        """Testa que /clients-list requer autenticação"""
        response = client.get("/clients-list")
        assert response.status_code == 401
    
    def test_clients_list_with_auth(self):
        """Testa /clients-list com autenticação"""
        self.login_as_admin()
        response = client.get("/clients-list")
        assert response.status_code == 200
        data = response.json()
        assert "clients" in data
    
    def test_create_client_requires_auth(self):
        """Testa que /create-client requer autenticação"""
        response = client.post("/create-client", json={"client_name": "Test"})
        # Pode ser 401 (sem auth) ou 403 (sem CSRF), ambos indicam proteção
        assert response.status_code in [401, 403]
    
    def test_create_client_requires_csrf(self):
        """Testa que /create-client requer CSRF token"""
        self.login_as_admin()
        response = client.post("/create-client", json={"client_name": "Test"})
        assert response.status_code == 403
    
    def test_create_client_with_auth_and_csrf(self):
        """Testa /create-client com autenticação e CSRF"""
        csrf_token = self.login_as_admin()
        response = client.post(
            "/create-client",
            json={"client_name": "TESTE_Client_New"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode ser 200 ou 400 (se já existe), mas não 401 ou 403
        assert response.status_code not in [401, 403]
    
    def test_delete_client_requires_admin(self):
        """Testa que /delete-client requer admin"""
        # Login como commercialista
        csrf_token = self.login_as_commercialista()
        
        response = client.post(
            "/delete-client",
            json={"client_name": "NonExistentClient"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Deve ser 403 (sem permissão admin) antes de tentar deletar
        assert response.status_code == 403
    
    def test_rename_client_requires_commercialista(self):
        """Testa que /rename-client requer commercialista ou admin"""
        csrf_token = self.login_as_admin()
        response = client.post(
            "/rename-client",
            json={"old_name": "Test", "new_name": "Test2"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode ser 404 (cliente não existe) mas não 403
        assert response.status_code != 403


class TestDocumentEndpoints:
    """Testes de endpoints de documentos"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup e teardown para cada teste"""
        client.cookies.clear()
        yield
        client.cookies.clear()
    
    def login_as_admin(self):
        """Helper para login como admin"""
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        return login_response.json()["csrf_token"]
    
    def login_as_commercialista(self):
        """Helper para login como commercialista"""
        login_response = client.post("/auth/login", json={
            "username": "commercialista",
            "password": "test123"
        })
        return login_response.json()["csrf_token"]
    
    def test_upload_requires_auth(self):
        """Testa que /upload requer autenticação"""
        response = client.post("/upload", files={"file": ("test.txt", b"test", "text/plain")})
        # Pode ser 401 (sem auth) ou 403 (sem CSRF), ambos indicam proteção
        assert response.status_code in [401, 403]
    
    def test_upload_requires_csrf(self):
        """Testa que /upload requer CSRF token"""
        self.login_as_admin()
        response = client.post("/upload", files={"file": ("test.txt", b"test", "text/plain")})
        assert response.status_code == 403
    
    def test_upload_with_auth_and_csrf(self):
        """Testa /upload com autenticação e CSRF"""
        csrf_token = self.login_as_admin()
        response = client.post(
            "/upload",
            files={"file": ("test.txt", b"test content", "text/plain")},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode ser 200 ou 400 (tipo não permitido), mas não 401 ou 403
        assert response.status_code not in [401, 403]
    
    def test_upload_client_doc_requires_auth(self):
        """Testa que /upload-client-doc requer autenticação"""
        response = client.post(
            "/upload-client-doc",
            files={"file": ("test.txt", b"test", "text/plain")},
            data={"client_name": "Test"}
        )
        # Pode ser 401 (sem auth) ou 403 (sem CSRF), ambos indicam proteção
        assert response.status_code in [401, 403]
    
    def test_upload_client_doc_requires_csrf(self):
        """Testa que /upload-client-doc requer CSRF token"""
        self.login_as_admin()
        response = client.post(
            "/upload-client-doc",
            files={"file": ("test.txt", b"test", "text/plain")},
            data={"client_name": "Test"}
        )
        assert response.status_code in [401, 403]
    
    def test_upload_client_doc_with_auth_and_csrf(self):
        """Testa /upload-client-doc com autenticação e CSRF"""
        csrf_token = self.login_as_admin()
        response = client.post(
            "/upload-client-doc",
            files={"file": ("test.txt", b"test content", "text/plain")},
            data={"client_name": "TESTE_Client001"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode ser 200 ou 404 (cliente não existe), mas não 401 ou 403
        assert response.status_code not in [401, 403]
    
    def test_delete_doc_requires_admin(self):
        """Testa que /delete-doc requer admin"""
        # Login como commercialista
        csrf_token = self.login_as_commercialista()
        
        response = client.post(
            "/delete-doc",
            json={"client_name": "NonExistentClient", "doc_name": "test.txt"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Deve ser 403 (sem permissão admin) antes de tentar deletar
        assert response.status_code == 403


class TestChatEndpoints:
    """Testes de endpoints de chat"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup e teardown para cada teste"""
        client.cookies.clear()
        yield
        client.cookies.clear()
    
    def login_as_admin(self):
        """Helper para login como admin"""
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        return login_response.json()["csrf_token"]
    
    def test_chat_requires_auth(self):
        """Testa que /chat requer autenticação"""
        response = client.post("/chat", json={"message": "test"})
        # Pode ser 401 (sem auth) ou 403 (sem CSRF), ambos indicam proteção
        assert response.status_code in [401, 403]
    
    def test_chat_requires_csrf(self):
        """Testa que /chat requer CSRF token"""
        self.login_as_admin()
        response = client.post("/chat", json={"message": "test"})
        assert response.status_code == 403
    
    def test_chat_with_auth_and_csrf(self):
        """Testa /chat com autenticação e CSRF"""
        csrf_token = self.login_as_admin()
        response = client.post(
            "/chat",
            json={"message": "test"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode falhar por outros motivos (Ollama não disponível), mas não por auth/CSRF
        assert response.status_code not in [401, 403]
    
    def test_load_clients_requires_auth(self):
        """Testa que /load-clients requer autenticação"""
        response = client.post("/load-clients")
        # Pode ser 401 (sem auth) ou 403 (sem CSRF), ambos indicam proteção
        assert response.status_code in [401, 403]
    
    def test_search_client_requires_auth(self):
        """Testa que /search-client requer autenticação"""
        response = client.post("/search-client", json={"name": "test"})
        # Pode ser 401 (sem auth) ou 403 (sem CSRF), ambos indicam proteção
        assert response.status_code in [401, 403]


class TestRoleBasedAccess:
    """Testes de autorização por papel"""
    
    def login_as_admin(self):
        """Helper para login como admin"""
        login_response = client.post("/auth/login", json={
            "username": "admin",
            "password": "admin123"
        })
        return login_response.json()["csrf_token"]
    
    def login_as_commercialista(self):
        """Helper para login como commercialista"""
        login_response = client.post("/auth/login", json={
            "username": "commercialista",
            "password": "test123"
        })
        return login_response.json()["csrf_token"]
    
    def test_admin_can_access_admin_endpoints(self):
        """Testa que admin pode acessar endpoints admin"""
        client.cookies.clear()
        csrf_token = self.login_as_admin()
        
        response = client.post(
            "/delete-client",
            json={"client_name": "NonExistentClient"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode ser 404 (cliente não existe) mas não 403
        assert response.status_code != 403
        client.cookies.clear()
    
    def test_commercialista_cannot_access_admin_endpoints(self):
        """Testa que commercialista não pode acessar endpoints admin"""
        client.cookies.clear()
        csrf_token = self.login_as_commercialista()
        
        response = client.post(
            "/delete-client",
            json={"client_name": "NonExistentClient"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        assert response.status_code == 403
        client.cookies.clear()
    
    def test_commercialista_can_access_commercialista_endpoints(self):
        """Testa que commercialista pode acessar endpoints commercialista"""
        client.cookies.clear()
        csrf_token = self.login_as_commercialista()
        
        response = client.post(
            "/create-client",
            json={"client_name": "TESTE_Client"},
            headers={CSRF_HEADER_NAME: csrf_token}
        )
        # Pode ser 200 ou 400, mas não 403
        assert response.status_code != 403
        client.cookies.clear()
