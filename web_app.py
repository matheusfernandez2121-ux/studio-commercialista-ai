"""Studio Commercialista AI - FastAPI Application"""
from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Depends, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import uvicorn
import shutil
from datetime import datetime, timedelta
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from app.config import (
    ALLOWED_ORIGINS, CLIENTI_DIR, UPLOAD_DIR, UPLOAD_MAX_SIZE_MB, ALLOWED_FILE_TYPES,
    COOKIE_NAME, COOKIE_SECURE, COOKIE_SAMESITE, COOKIE_MAX_AGE,
    CSRF_COOKIE_NAME, CSRF_HEADER_NAME
)
from app.security import (
    verify_password, get_password_hash, create_access_token,
    validate_file_path, generate_safe_filename, blacklist_token, generate_csrf_token,
    check_rate_limit, reset_rate_limit, LOGIN_ATTEMPTS
)
from app.dependencies import (
    get_current_user, get_current_user_optional, require_admin, require_commercialista,
    verify_csrf, USERS
)
from app.session_manager import SessionManager
from app.audit import AuditMiddleware
from app.database import get_db
from app.document_processor import get_processor
from chat import DocumentChat
from classifier import DocumentClassifier

# Sistema de usuários - SEM credenciais hardcoded em produção
# Para desenvolvimento/teste, usar create_admin.py
# TEMPORÁRIO: Usuário admin para teste visual
USERS.update({
    "admin": {
        "username": "admin",
        "password_hash": get_password_hash("admin"),
        "role": "admin",
        "email": "admin@test.com"
    }
})

app = FastAPI(title="Studio Commercialista AI")

# Static files
app.mount("/static", StaticFiles(directory="templates"), name="static")

# CORS - configurável via variável de ambiente
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", CSRF_HEADER_NAME],
)

# Audit log middleware
app.add_middleware(AuditMiddleware)

# Session manager
session_manager = SessionManager()

# Document chat
chat = DocumentChat(clienti_dir=str(CLIENTI_DIR), upload_dir=str(UPLOAD_DIR))
classifier = DocumentClassifier()

# Database and processor
db = get_db()
processor = get_processor()


def normalize_client_name(name: str) -> str:
    """Normaliza nome do cliente: espaços -> underscores, title case"""
    normalized = name.replace(" ", "_")
    normalized = normalized.title()
    return normalized


def find_client_folder(name: str) -> str:
    """Tenta encontrar a pasta do cliente, tentando variações do nome"""
    existing_folders = [d.name for d in CLIENTI_DIR.iterdir() if d.is_dir()]

    if name in existing_folders:
        return name

    normalized = normalize_client_name(name)
    if normalized in existing_folders:
        return normalized

    lower_underscore = name.lower().replace(" ", "_")
    if lower_underscore in existing_folders:
        return lower_underscore

    lower_no_underscore = name.lower().replace("_", "").replace(" ", "")
    for folder in existing_folders:
        folder_lower = folder.lower().replace("_", "").replace(" ", "")
        if folder_lower == lower_no_underscore:
            return folder

    return normalized


@app.get("/", response_class=HTMLResponse)
async def home():
    template_path = Path(__file__).parent / "templates" / "index.html"
    with open(template_path, 'r', encoding='utf-8') as f:
        return f.read()


@app.post("/debug/clear-rate-limit")
async def clear_rate_limit():
    """Endpoint temporário para limpar rate limit (APENAS PARA TESTE)"""
    LOGIN_ATTEMPTS.clear()
    return {"message": "Rate limit cleared"}


# Authentication endpoints
@app.post("/auth/login")
async def login(request: dict, response: Response, req: Request):
    """Login de usuário - retorna cookie HttpOnly"""
    username = request.get("username")
    password = request.get("password")
    
    if not username or not password:
        raise HTTPException(status_code=400, detail="Username e password são obrigatórios")
    
    # Rate limiting por IP
    client_ip = req.client.host if req.client else "unknown"
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Muitas tentativas de login. Tente novamente em 5 minutos."
        )
    
    user = USERS.get(username)
    if not user or not verify_password(password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    
    # Login bem-sucedido, resetar rate limit
    reset_rate_limit(client_ip)
    
    # Criar token JWT
    access_token = create_access_token(data={"sub": username})
    
    # Gerar CSRF token
    csrf_token = generate_csrf_token()
    
    # Configurar cookies HttpOnly
    response.set_cookie(
        key=COOKIE_NAME,
        value=access_token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE
    )
    
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=COOKIE_MAX_AGE,
        httponly=False,  # CSRF cookie deve ser legível por JS
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE
    )
    
    return {
        "message": "Login realizado com sucesso",
        "user": {
            "username": user["username"],
            "role": user["role"],
            "email": user["email"]
        },
        "csrf_token": csrf_token  # Frontend precisa para headers
    }


@app.post("/auth/logout")
async def logout(request: Request, response: Response):
    """Logout de usuário - invalida token no servidor"""
    # Obter token do cookie
    token = request.cookies.get(COOKIE_NAME)
    
    if token:
        # Adicionar à blacklist
        blacklist_token(token)
    
    # Remover cookies
    response.delete_cookie(key=COOKIE_NAME)
    response.delete_cookie(key=CSRF_COOKIE_NAME)
    
    return {"message": "Logout realizado com sucesso"}


@app.get("/auth/me")
async def get_current_user_info(request: Request):
    """Obtém informações do usuário atual"""
    current_user = await get_current_user(request)
    user = USERS.get(current_user)
    
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    
    return {
        "username": user["username"],
        "role": user["role"],
        "email": user["email"]
    }


# Client management endpoints (protegidos com CSRF)
@app.get("/clients-list")
async def clients_list(request: Request):
    """Lista todos os clientes"""
    await get_current_user(request)
    
    if not CLIENTI_DIR.exists():
        return {"clients": []}

    clients = [d.name for d in CLIENTI_DIR.iterdir() if d.is_dir()]
    return {"clients": clients}


@app.post("/create-client")
async def create_client(request: dict, req: Request):
    """Cria novo cliente"""
    await verify_csrf(req, require_commercialista)
    
    client_name = request.get("client_name", "")
    if not client_name:
        raise HTTPException(status_code=400, detail="Nome do cliente é obrigatório")
    
    # Normalizar nome
    normalized = normalize_client_name(client_name)
    client_path = CLIENTI_DIR / normalized
    
    if client_path.exists():
        raise HTTPException(status_code=400, detail="Cliente já existe")
    
    # Criar pasta
    client_path.mkdir(parents=True, exist_ok=True)
    
    # Criar arquivo de cliente padrão
    client_file = client_path / "cliente.txt"
    with open(client_file, 'w', encoding='utf-8') as f:
        f.write(f"SCHEDA CLIENTE\n{'='*50}\n")
        f.write(f"Nome: {normalized}\n")
        f.write(f"Cognome: \n")
        f.write(f"Data di nascita: \n")
        f.write(f"Località: \n")
        f.write(f"Codice Fiscale: \n")
        f.write(f"Telefone: \n")
        f.write(f"Email: \n")
        f.write(f"P.IVA: \n\n")
        f.write(f"NOTE:\n")
        f.write(f"Cliente attivo dal {datetime.now().year}\n")
        f.write(f"Attività: \n")
    
    return {"message": f"✅ Cliente '{normalized}' criado com sucesso!"}


@app.post("/delete-client")
async def delete_client(request: dict, req: Request):
    """Deleta cliente"""
    await verify_csrf(req, require_admin)
    
    client_name = request.get("client_name", "")
    if not client_name:
        raise HTTPException(status_code=400, detail="Nome do cliente é obrigatório")
    
    client_folder = find_client_folder(client_name)
    client_path = CLIENTI_DIR / client_folder
    
    if not client_path.exists():
        raise HTTPException(status_code=404, detail=f"Cliente '{client_name}' não encontrado")
    
    try:
        shutil.rmtree(client_path)
        return {"message": f"✅ Cliente '{client_folder}' eliminado com sucesso!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"❌ Erro: {str(e)}")


@app.post("/rename-client")
async def rename_client(request: dict, req: Request):
    """Renomeia cliente"""
    await verify_csrf(req, require_commercialista)
    
    old_name = request.get("old_name", "")
    new_name = request.get("new_name", "")
    
    if not old_name or not new_name:
        raise HTTPException(status_code=400, detail="Nome antigo e novo são obrigatórios")
    
    old_folder = find_client_folder(old_name)
    old_path = CLIENTI_DIR / old_folder
    
    if not old_path.exists():
        raise HTTPException(status_code=404, detail=f"Cliente '{old_name}' não encontrado")
    
    # Normalizar novo nome
    new_normalized = normalize_client_name(new_name)
    new_path = CLIENTI_DIR / new_normalized
    
    if new_path.exists():
        raise HTTPException(status_code=400, detail=f"Cliente '{new_normalized}' já existe")
    
    try:
        old_path.rename(new_path)
        return {"message": f"✅ Cliente renomeado de '{old_folder}' para '{new_normalized}'!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"❌ Erro: {str(e)}")


# Upload endpoints (protegidos com CSRF)
@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    req: Request = None
):
    """Upload de arquivo para pasta uploads"""
    await verify_csrf(req)
    
    # Verificar tamanho
    content = await file.read()
    file_size_mb = len(content) / (1024 * 1024)
    
    if file_size_mb > UPLOAD_MAX_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"Arquivo muito grande. Máximo: {UPLOAD_MAX_SIZE_MB}MB"
        )
    
    # Verificar tipo
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Tipo de arquivo não permitido. Permitidos: {', '.join(ALLOWED_FILE_TYPES)}"
        )
    
    # Gerar nome seguro
    safe_filename = generate_safe_filename(file.filename)
    file_path = UPLOAD_DIR / safe_filename
    
    # Validar caminho
    try:
        validate_file_path(file_path, UPLOAD_DIR)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Salvar arquivo
    with open(file_path, 'wb') as f:
        f.write(content)
    
    # Carregar no chat
    chat.load_document(str(file_path))
    
    return {"message": f"✅ File '{file.filename}' caricato con successo! Puoi farmi domande sul documento."}


@app.post("/upload-client-doc")
async def upload_client_doc(
    file: UploadFile = File(...),
    client_name: str = Form(...),
    req: Request = None
):
    """Upload de documento para cliente específico"""
    await verify_csrf(req)
    
    # Verificar tamanho
    content = await file.read()
    file_size_mb = len(content) / (1024 * 1024)
    
    if file_size_mb > UPLOAD_MAX_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"Arquivo muito grande. Máximo: {UPLOAD_MAX_SIZE_MB}MB"
        )
    
    # Verificar tipo
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Tipo de arquivo não permitido. Permitidos: {', '.join(ALLOWED_FILE_TYPES)}"
        )
    
    # Encontrar pasta do cliente
    client_folder = find_client_folder(client_name)
    client_path = CLIENTI_DIR / client_folder
    
    if not client_path.exists():
        raise HTTPException(status_code=404, detail=f"Cliente '{client_name}' não encontrado")
    
    # Gerar nome seguro
    safe_filename = generate_safe_filename(file.filename)
    file_path = client_path / safe_filename
    
    # Validar caminho
    try:
        validate_file_path(file_path, CLIENTI_DIR)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Salvar arquivo
    with open(file_path, 'wb') as f:
        f.write(content)
    
    # Processar documento
    result = processor.process_upload(
        str(file_path),
        client_folder,
        file.filename
    )
    
    if result.get('success'):
        return {
            "message": f"✅ Documento '{file.filename}' adicionado a {client_folder} e processado!",
            "doc_id": result['doc_id'],
            "classification": result.get('classification'),
            "pages": result.get('pages', 0)
        }
    else:
        return {
            "message": f"⚠️ Documento '{file.filename}' adicionado a {client_folder}, mas houve erro no processamento.",
            "doc_id": result['doc_id'],
            "error": result.get('error')
        }


@app.post("/delete-doc")
async def delete_doc(request: dict, req: Request):
    """Deleta documento de cliente"""
    await verify_csrf(req, require_admin)
    
    client_name = request.get("client_name", "")
    doc_name = request.get("doc_name", "")
    
    if not client_name or not doc_name:
        raise HTTPException(status_code=400, detail="Nome do cliente e documento são obrigatórios")
    
    client_folder = find_client_folder(client_name)
    doc_path = CLIENTI_DIR / client_folder / doc_name
    
    # Validar caminho
    try:
        validate_file_path(doc_path, CLIENTI_DIR)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    if not doc_path.exists():
        raise HTTPException(status_code=404, detail=f"Documento '{doc_name}' não encontrado em {client_folder}")
    
    try:
        doc_path.unlink()
        return {"message": f"✅ Documento '{doc_name}' eliminado da {client_folder}!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"❌ Erro: {str(e)}")


# Chat endpoints (protegidos com CSRF)
@app.post("/chat")
async def chat_endpoint(request: dict, req: Request):
    """Chat com IA"""
    await verify_csrf(req)
    
    message = request.get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="Mensagem é obrigatória")
    
    # Verificar se há cliente selecionado
    client_info = chat.get_client_info()
    
    # Se não há cliente, verificar se mensagem é sobre busca
    if not client_info:
        # Tentar extrair nome do cliente da mensagem
        # Por enquanto, usar chat global
        response = chat.chat(message)
        return {"response": response, "client": None}
    
    # Buscar documentos relevantes antes de chamar IA
    search_results = chat.search_client_documents(message, limit=5)
    
    # Construir contexto com trechos relevantes
    if search_results:
        context_parts = []
        for result in search_results:
            context_parts.append(
                f"=== {result['filename']} (Página {result['page_number']}) ===\n"
                f"{result['text_content']}\n"
            )
        
        # Adicionar contexto temporário para esta mensagem
        original_context = chat.document_context
        chat.document_context = "\n".join(context_parts)
        
        response = chat.chat(message)
        
        # Restaurar contexto original
        chat.document_context = original_context
        
        return {
            "response": response,
            "client": client_info,
            "sources": [
                {
                    "filename": r['filename'],
                    "page": r['page_number']
                }
                for r in search_results
            ]
        }
    else:
        # Sem resultados de busca, usar contexto completo do cliente
        response = chat.chat(message)
        return {
            "response": response,
            "client": client_info,
            "sources": []
        }


@app.post("/load-clients")
async def load_clients(req: Request):
    """Carrega todos os clientes no contexto"""
    await verify_csrf(req)
    
    chat.load_directory(str(CLIENTI_DIR))
    return {"message": "✅ Tutti i clienti caricati! Ora puoi farmi domande su di loro."}


@app.post("/search-client")
async def search_client(request: dict, req: Request):
    """Busca cliente por nome"""
    await verify_csrf(req)
    
    name = request.get("name", "")
    if not name:
        raise HTTPException(status_code=400, detail="Nome é obrigatório")
    
    result = chat.search_client(str(CLIENTI_DIR), name)
    return {"message": str(result)}


# Document management endpoints
@app.get("/documents/{client_name}")
async def get_client_documents(client_name: str, request: Request):
    """Obtém documentos de um cliente"""
    await get_current_user(request)
    
    client_folder = find_client_folder(client_name)
    docs = db.get_documents_by_client(client_folder)
    
    return {
        "client_name": client_folder,
        "documents": docs,
        "count": len(docs)
    }


@app.get("/documents/{client_name}/{doc_id}")
async def get_document_detail(client_name: str, doc_id: int, request: Request):
    """Obtém detalhes de um documento"""
    await get_current_user(request)
    
    doc = db.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento não encontrado")
    
    # Verificar se pertence ao cliente
    client_folder = find_client_folder(client_name)
    if doc['client_name'] != client_folder:
        raise HTTPException(status_code=403, detail="Documento não pertence a este cliente")
    
    # Obter páginas
    pages = db.get_document_pages(doc_id)
    
    return {
        "document": doc,
        "pages": pages
    }


@app.post("/documents/{doc_id}/confirm-review")
async def confirm_document_review(doc_id: int, req: Request):
    """Confirma revisão de documento"""
    await verify_csrf(req)
    
    doc = db.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento não encontrado")
    
    db.confirm_review(doc_id)
    return {"message": "Documento confirmado com sucesso"}


@app.post("/documents/{doc_id}/reprocess")
async def reprocess_document(doc_id: int, req: Request):
    """Reprocessa documento"""
    await verify_csrf(req)
    
    doc = db.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento não encontrado")
    
    result = processor.process_document(doc_id)
    return result


# Chat context endpoints
@app.post("/chat/set-client")
async def set_chat_client(request: dict, req: Request):
    """Define cliente para contexto do chat"""
    await verify_csrf(req)
    
    client_name = request.get("client_name", "")
    if not client_name:
        raise HTTPException(status_code=400, detail="Nome do cliente é obrigatório")
    
    client_folder = find_client_folder(client_name)
    
    # Verificar se cliente existe
    client_path = CLIENTI_DIR / client_folder
    if not client_path.exists():
        raise HTTPException(status_code=404, detail=f"Cliente '{client_name}' não encontrado")
    
    # Definir contexto
    success = chat.set_client_context(client_folder)
    
    if success:
        client_info = chat.get_client_info()
        return {
            "message": f"Contexto definido para {client_folder}",
            "client": client_info
        }
    else:
        raise HTTPException(status_code=500, detail="Erro ao definir contexto")


@app.post("/chat/clear-client")
async def clear_chat_client(req: Request):
    """Limpa contexto de cliente do chat"""
    await verify_csrf(req)
    
    chat.clear_client_context()
    return {"message": "Contexto de cliente limpo"}


@app.get("/chat/client-info")
async def get_chat_client_info(request: Request):
    """Obtém informações do cliente atual no chat"""
    await get_current_user(request)
    
    client_info = chat.get_client_info()
    return {"client": client_info}


# Dashboard stats
@app.get("/documents/stats")
async def get_documents_stats(request: Request):
    """Obtém estatísticas para dashboard"""
    await get_current_user(request)
    
    # Total de clientes
    total_clients = len([d for d in CLIENTI_DIR.iterdir() if d.is_dir()]) if CLIENTI_DIR.exists() else 0
    
    # Estatísticas de documentos
    stats = db.get_stats()
    
    # Calcular pendências
    pending_review = stats.get('status_counts', {}).get('completed', 0)
    error_count = stats.get('status_counts', {}).get('error', 0)
    
    return {
        "total_clients": total_clients,
        "total_documents": stats.get('total_documents', 0),
        "pending_review": pending_review,
        "error_count": error_count,
        "status_counts": stats.get('status_counts', {}),
        "client_counts": stats.get('client_counts', {})
    }


@app.post("/test-network-path")
async def test_network_path(request: dict, req: Request):
    """DEPRECATED: Removido por segurança"""
    await verify_csrf(req, require_admin)
    raise HTTPException(
        status_code=410,
        detail="Esta funcionalidade foi removida por segurança. Use CLIENTI_DIR no servidor."
    )


@app.post("/set-network-path")
async def set_network_path(request: dict, req: Request):
    """DEPRECATED: Removido por segurança"""
    await verify_csrf(req, require_admin)
    raise HTTPException(
        status_code=410,
        detail="Esta funcionalidade foi removida por segurança. Use CLIENTI_DIR no servidor."
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
