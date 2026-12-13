"""Configuração para testes"""
import os
import pytest
from pathlib import Path

# Configurar variáveis de ambiente para testes
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:8000,http://127.0.0.1:8000"
os.environ["UPLOAD_MAX_SIZE_MB"] = "5"
os.environ["ALLOWED_FILE_TYPES"] = ".pdf,.xlsx,.xls,.txt,.md,.csv"

# Usar diretórios temporários para testes
os.environ["CLIENTI_DIR"] = "/tmp/test_clienti"
os.environ["UPLOAD_DIR"] = "/tmp/test_uploads"

# Configurar usuários de teste
@pytest.fixture(autouse=True)
def setup_test_users():
    """Configura usuários de teste para cada teste"""
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from app.dependencies import USERS
    from app.security import get_password_hash

    # Limpar usuários existentes
    USERS.clear()

    # Adicionar usuários de teste
    USERS.update({
        "admin": {
            "username": "admin",
            "password_hash": get_password_hash("admin_test_pass"),
            "role": "admin",
            "email": "admin@test.com"
        },
        "commercialista": {
            "username": "commercialista",
            "password_hash": get_password_hash("commercialista_test_pass"),
            "role": "commercialista",
            "email": "commercialista@test.com"
        }
    })

    yield

    # Limpar após teste
    USERS.clear()
