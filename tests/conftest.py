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
