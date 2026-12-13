# Studio Commercialista AI

Sistema de IA local para estúdio commercialista italiano com interface web e integração Ollama.

## 🔒 Segurança (Fase 0.1)

### Autenticação
- **JWT em cookie HttpOnly** (não acessível via JavaScript)
- **CSRF protection** com token duplo (cookie + header)
- **Hash de senha** com Argon2id
- **Variável de ambiente obrigatória**: `JWT_SECRET_KEY`
- **Roles**: `admin`, `commercialista`
- **Logout efetivo** com blacklist de token

### Configuração de Ambiente

Crie um arquivo `.env` (não versionado) com:

```bash
# JWT
JWT_SECRET_KEY=sua-chave-secreta-aqui-mude-isto
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS
ALLOWED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
# Em produção: ALLOWED_ORIGINS=https://seudominio.com

# Upload
UPLOAD_MAX_SIZE_MB=10
ALLOWED_FILE_TYPES=.pdf,.xlsx,.xls,.txt,.md,.csv

# Paths
# CLIENTI_DIR=/caminho/para/pasta/clienti
# UPLOAD_DIR=/caminho/para/pasta/uploads

# Audit
AUDIT_LOG_LEVEL=INFO

# Cookie (produção)
COOKIE_SECURE=true  # HTTPS only
COOKIE_SAMESITE=strict  # strict, lax, none
```

### Usuários de Teste (MVP - NÃO USAR EM PRODUÇÃO)

```python
# Em web_app.py - USERS dict
USERS = {
    "admin": {
        "username": "admin",
        "password_hash": get_password_hash("admin123"),  # ⚠️ SENHA FRACA
        "role": "admin",
        "email": "admin@example.com"
    },
    "commercialista": {
        "username": "commercialista",
        "password_hash": get_password_hash("test123"),  # ⚠️ SENHA FRACA
        "role": "commercialista",
        "email": "commercialista@example.com"
    }
}
```

**⚠️ IMPORTANTE - LIMITAÇÕES CONHECIDAS:**

1. **Usuários hardcoded**: Em produção, usar banco de dados (SQLite/PostgreSQL)
2. **Senhas fracas**: `admin123` e `test123` são apenas para desenvolvimento
3. **Blacklist em memória**: Tokens revogados são perdidos em restart
4. **Rate limiting em memória**: Limites são perdidos em restart
5. **Sem HTTPS**: Usar proxy reverso (nginx) em produção
6. **Sem persistência**: Sessões e tokens não sobrevivem a restart

**🚫 PRODUÇÃO BLOQUEADA** até:
- Implementar banco de dados para usuários
- Implementar blacklist persistente (Redis/banco)
- Implementar rate limiting persistente
- Configurar HTTPS
- Usar senhas seguras

## 🚀 Instalação

```bash
# Clonar repositório
git clone https://github.com/matheusfernandez2121-ux/studio-commercialista-ai.git
cd studio-commercialista-ai

# Criar ambiente virtual
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Instalar dependências
pip install -r requirements.txt

# Configurar variáveis de ambiente
cp .env.example .env
# Edite .env com suas configurações
```

## 🏃 Executar

```bash
# Iniciar Ollama (em outro terminal)
ollama serve

# Baixar modelo
ollama pull qwen2.5:3b

# Iniciar aplicação
python web_app.py

# Acessar
http://localhost:8000
```

## 🧪 Testes

```bash
# Executar todos os testes
pytest tests/

# Executar testes específicos
pytest tests/test_auth.py
pytest tests/test_security.py
pytest tests/test_session.py

# Com coverage
pytest --cov=app tests/
```

## 📁 Estrutura

```
triagem-docs/
├── app/                    # Módulo de aplicação
│   ├── __init__.py
│   ├── config.py          # Configuração e variáveis de ambiente
│   ├── security.py        # Funções de segurança (JWT, hash, path)
│   ├── dependencies.py    # Dependências FastAPI (auth)
│   ├── session_manager.py # Gerenciamento de sessões
│   └── audit.py           # Middleware de audit log
├── templates/
│   └── index.html         # Interface web
├── fixtures/              # Dados de teste sintéticos
│   ├── clienti/
│   └── test_docs/
├── tests/                 # Testes automatizados
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_security.py
│   └── test_session.py
├── web_app.py             # Aplicação FastAPI
├── chat.py                # Chat com IA
├── classifier.py          # Classificador de documentos
├── .env.example           # Exemplo de configuração
└── requirements.txt       # Dependências Python
```

## 🔐 Segurança Implementada

### ✅ Autenticação e Autorização
- JWT em cookie HttpOnly
- Roles: admin, commercialista
- Proteção de endpoints sensíveis

### ✅ Proteção contra Ataques
- **Path traversal**: Validação de caminhos
- **XSS**: Escape de HTML/JS
- **CSRF**: CORS configurável
- **Upload**: Limite de tamanho e tipos permitidos

### ✅ Isolamento
- Sessões isoladas por usuário
- Contexto limpo ao trocar de cliente
- Audit log sem conteúdo confidencial

### ✅ Validação
- Schemas Pydantic (planejado)
- Sanitização de nomes de arquivo
- Validação de tipos de arquivo

## 📋 Plano de Limpeza de Dados Sensíveis

### Arquivos com dados identificáveis (conteúdo de teste):
```
clienti/Anna_Verdi/cliente.txt
clienti/Elena_Ferrari/cliente.txt
clienti/Giuseppe_Bianchi/cliente.txt
clienti/Marco_Neri/cliente.txt
clienti/Mario_Rossi/cliente.txt
clienti/Mario_Rossi/fattura_testo.txt
test_docs/f24_testo.txt
test_docs/fattura_testo.txt
test_docs/ricevuta_testo.txt
```

### Ações realizadas:
- ✅ Movidos para `fixtures/` com prefixo `TESTE_`
- ✅ Substituídos por dados 100% sintéticos
- ✅ `.gitignore` atualizado para ignorar dados reais

### Pendências (requerem aprovação):
- ⚠️ Limpeza de histórico Git (BFG ou git filter-branch)
- ⚠️ Force-push após limpeza
- ⚠️ Tornar repositório privado durante saneamento

## ⚠️ Limitações Conhecidas (PRODUÇÃO BLOQUEADA)

### 🔴 Bloqueadores para Produção

1. **Blacklist em memória**: Tokens revogados voltam a ser aceitos após restart
   - **Solução**: Usar Redis ou banco de dados
   - **Impacto**: Logout não é persistente

2. **Rate limiting em memória**: Limites são perdidos em restart
   - **Solução**: Usar Redis ou banco de dados
   - **Impacto**: Proteção contra brute force não é persistente

3. **Usuários hardcoded**: Senhas fracas em código
   - **Solução**: Banco de dados com hash Argon2id
   - **Impacto**: Não é seguro para produção

4. **Sem HTTPS**: Cookies não são seguros sem TLS
   - **Solução**: Proxy reverso (nginx) com certificado SSL
   - **Impacto**: Vulnerável a MITM

5. **Sem persistência de sessões**: Sessions perdidas em restart
   - **Solução**: Banco de dados ou Redis
   - **Impacto**: Usuários deslogados automaticamente

### 🟡 Melhorias Necessárias

6. **Sem refresh token**: Usuário deve fazer login novamente após 30 min
7. **Sem backup**: Implementar backup automático
8. **OCR**: Não implementado para PDFs escaneados
9. **Testes de carga**: Não testado para múltiplos usuários
10. **Monitoramento**: Sem métricas de performance

## 🛠️ Desenvolvimento

```bash
# Ativar ambiente virtual
venv\Scripts\activate

# Instalar dependências de desenvolvimento
pip install pytest pytest-asyncio httpx

# Rodar testes com coverage
pytest --cov=app --cov-report=html tests/

# Abrir relatório de coverage
start htmlcov/index.html
```

## 📝 Notas de Segurança

- **NÃO** commitar `.env` com secrets reais
- **NÃO** usar `shell=True` em subprocess
- **NÃO** armazenar credenciais em memória
- **NÃO** usar wildcard CORS em produção
- **SEMPRE** validar paths antes de operações de arquivo
- **SEMPRE** escapar conteúdo de usuário em HTML

## 🤝 Contribuição

1. Crie branch para novas features
2. Escreva testes para novas funcionalidades
3. Atualize README se necessário
4. Não faça merge sem revisão

## 📄 Licença

[Adicionar licença aqui]
