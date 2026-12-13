"""
Script para criar o primeiro administrador do sistema.

USO:
    python create_admin.py

Este script NÃO deve ser executado em produção.
Em produção, use variáveis de ambiente ou banco de dados.
"""
import sys
import os
from pathlib import Path

# Adicionar diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent))

from app.security import get_password_hash

# Carregar usuários atuais
USERS_FILE = Path(__file__).parent / "app" / "dependencies.py"


def create_admin():
    """Cria usuário admin com senha segura gerada aleatoriamente"""
    import secrets
    import string

    # Gerar senha segura
    alphabet = string.ascii_letters + string.digits + string.punctuation
    password = ''.join(secrets.choice(alphabet) for _ in range(32))

    print("=== CRIACAO DE PRIMEIRO ADMINISTRADOR ===")
    print(f"Senha gerada: {password}")
    print("\nIMPORTANTE: Guarde esta senha em local seguro!")
    print("Ela não será exibida novamente.\n")

    # Ler arquivo dependencies.py
    with open(USERS_FILE, 'r', encoding='utf-8') as f:
        content = f.read()

    # Adicionar usuário admin se não existir
    if '"admin"' not in content:
        password_hash = get_password_hash(password)

        new_content = content.replace(
            "USERS = {}",
            f'''USERS = {{
    "admin": {{
        "username": "admin",
        "password_hash": "{password_hash}",
        "role": "admin",
        "email": "admin@example.com"
    }}
}}'''
        )

        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            f.write(new_content)

        print("✓ Usuário admin criado com sucesso!")
        print("✓ Senha hash armazenada em app/dependencies.py")
        print("\nPróximos passos:")
        print("1. Guarde a senha em local seguro")
        print("2. Execute: python web_app.py")
        print("3. Acesse: http://localhost:8000")
        print("4. Faça login com: admin / [senha gerada]")
    else:
        print("⚠ Usuário admin já existe. Nada a fazer.")


if __name__ == "__main__":
    create_admin()
