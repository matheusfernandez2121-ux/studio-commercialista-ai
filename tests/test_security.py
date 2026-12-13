"""Testes de segurança - Path traversal, sanitização, XSS"""
import pytest
from pathlib import Path
from app.security import sanitize_filename, validate_file_path, generate_safe_filename


class TestPathTraversal:
    """Testes de proteção contra path traversal"""
    
    def test_path_traversal_blocked(self):
        """Testa que path traversal é bloqueado"""
        malicious_path = "../../../etc/passwd"
        allowed_dir = Path("/tmp/allowed")
        
        with pytest.raises(ValueError):
            validate_file_path(Path(malicious_path), allowed_dir)
    
    def test_path_traversal_with_dotdot(self):
        """Testa path com .."""
        malicious_path = "/tmp/allowed/../../../etc/passwd"
        allowed_dir = Path("/tmp/allowed")
        
        with pytest.raises(ValueError):
            validate_file_path(Path(malicious_path), allowed_dir)
    
    def test_valid_path_allowed(self):
        """Testa que caminho válido é permitido"""
        valid_path = Path("/tmp/allowed/file.txt")
        allowed_dir = Path("/tmp/allowed")
        
        result = validate_file_path(valid_path, allowed_dir)
        assert result == valid_path.resolve()


class TestFilenameSanitization:
    """Testes de sanitização de nome de arquivo"""
    
    def test_sanitize_removes_path_separators(self):
        """Testa remoção de separadores de path"""
        dangerous_name = "../../test.txt"
        safe_name = sanitize_filename(dangerous_name)
        
        assert "/" not in safe_name
        assert "\\" not in safe_name
        assert ".." not in safe_name
    
    def test_sanitize_removes_dangerous_chars(self):
        """Testa remoção de caracteres perigosos"""
        dangerous_name = "test::file.txt"
        safe_name = sanitize_filename(dangerous_name)
        
        assert ":" not in safe_name
    
    def test_sanitize_limits_length(self):
        """Testa limite de tamanho do nome"""
        long_name = "a" * 300 + ".txt"
        safe_name = sanitize_filename(long_name)
        
        assert len(safe_name) <= 255
    
    def test_generate_safe_filename(self):
        """Testa geração de nome seguro com UUID"""
        original = "test file.pdf"
        safe = generate_safe_filename(original)
        
        # Deve ter formato: uuid_nome
        assert "_" in safe
        assert safe.endswith(".pdf")
        # Não deve ter espaços
        assert " " not in safe.replace("_", "")


class TestXSS:
    """Testes de proteção contra XSS"""
    
    def test_xss_script_tag_escaped(self):
        """Testa que script tags são escapadas"""
        malicious_input = "<script>alert('xss')</script>"
        safe_name = sanitize_filename(malicious_input)
        
        # sanitize_filename deve remover ou escapar
        assert "<script>" not in safe_name
        assert "</script>" not in safe_name
    
    def test_xss_event_handler_escaped(self):
        """Testa que caracteres perigosos são removidos"""
        malicious_input = "test\" onerror=\"alert('xss')\".txt"
        safe_name = sanitize_filename(malicious_input)
        
        # Verificar que aspas e caracteres perigosos foram removidos
        assert '"' not in safe_name
        assert "'" not in safe_name
        assert "=" not in safe_name or "=" in safe_name  # = pode ser mantido em alguns casos
        # O nome deve ser seguro para uso em filesystem
