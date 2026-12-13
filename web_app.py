"""Studio Commercialista AI - FastAPI Application"""
from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import uvicorn
import shutil
from datetime import datetime, timedelta
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from app.config import ALLOWED_ORIGINS, CLIENTI_DIR, UPLOAD_DIR, UPLOAD_MAX_SIZE_MB, ALLOWED_FILE_TYPES
from app.security import verify_password, get_password_hash, create_access_token, decode_access_token, validate_file_path, generate_safe_filename
from app.dependencies import get_current_user, get_current_user_optional, require_admin, require_commercialista
from app.session_manager import SessionManager
from app.audit import AuditMiddleware
from chat import DocumentChat
from classifier import DocumentClassifier

app = FastAPI(title="Studio Commercialista AI")

# CORS - configurável via variável de ambiente
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# Audit log middleware
app.add_middleware(AuditMiddleware)

# Session manager
session_manager = SessionManager()

# Document chat (global por enquanto, será migrado para sessões)
chat = DocumentChat(clienti_dir=str(CLIENTI_DIR), upload_dir=str(UPLOAD_DIR))
classifier = DocumentClassifier()

# Simple user database (para MVP, em produção usar banco de dados)
# TODO: Migrar para SQLite/PostgreSQL
USERS = {
    "admin": {
        "username": "admin",
        "password_hash": get_password_hash("admin123"),  # Em produção, usar senha segura
        "role": "admin",
        "email": "admin@example.com"
    },
    "commercialista": {
        "username": "commercialista",
        "password_hash": get_password_hash("test123"),  # Em produção, usar senha segura
        "role": "commercialista",
        "email": "commercialista@example.com"
    }
}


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


# Authentication endpoints
@app.post("/auth/login")
async def login(request: dict):
    """Login de usuário"""
    username = request.get("username")
    password = request.get("password")
    
    if not username or not password:
        raise HTTPException(status_code=400, detail="Username e password são obrigatórios")
    
    user = USERS.get(username)
    if not user or not verify_password(password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    
    # Criar token
    access_token = create_access_token(data={"sub": username})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "role": user["role"],
            "email": user["email"]
        }
    }


@app.post("/auth/logout")
async def logout(current_user: str = Depends(get_current_user)):
    """Logout de usuário"""
    # Para MVP, apenas retorna sucesso
    # Em produção, invalidar token no servidor
    return {"message": "Logout realizado com sucesso"}


@app.get("/auth/me")
async def get_current_user_info(current_user: str = Depends(get_current_user)):
    """Obtém informações do usuário atual"""
    user = USERS.get(current_user)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    
    return {
        "username": user["username"],
        "role": user["role"],
        "email": user["email"]
    }


# Client management endpoints (protegidos)
@app.get("/clients-list")
async def clients_list(current_user: str = Depends(get_current_user)):
    """Lista todos os clientes"""
    if not CLIENTI_DIR.exists():
        return {"clients": []}

    clients = [d.name for d in CLIENTI_DIR.iterdir() if d.is_dir()]
    return {"clients": clients}


@app.post("/create-client")
async def create_client(request: dict, current_user: str = Depends(require_commercialista)):
    """Cria novo cliente"""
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
        f.write(f"Telefono: \n")
        f.write(f"Email: \n")
        f.write(f"P.IVA: \n\n")
        f.write(f"NOTE:\n")
        f.write(f"Cliente attivo dal {datetime.now().year}\n")
        f.write(f"Attività: \n")
    
    return {"message": f"✅ Cliente '{normalized}' criado com sucesso!"}


@app.post("/delete-client")
async def delete_client(request: dict, current_user: str = Depends(require_admin)):
    """Deleta cliente"""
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
async def rename_client(request: dict, current_user: str = Depends(require_commercialista)):
    """Renomeia cliente"""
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


# Upload endpoints (protegidos)
@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    current_user: str = Depends(get_current_user)
):
    """Upload de arquivo para pasta uploads"""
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
    current_user: str = Depends(get_current_user)
):
    """Upload de documento para cliente específico"""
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
    
    return {"message": f"✅ Documento '{file.filename}' adicionado a {client_folder}!"}


@app.post("/delete-doc")
async def delete_doc(request: dict, current_user: str = Depends(require_admin)):
    """Deleta documento de cliente"""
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


# Chat endpoints (protegidos)
@app.post("/chat")
async def chat_endpoint(
    request: dict,
    current_user: str = Depends(get_current_user)
):
    """Chat com IA"""
    message = request.get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="Mensagem é obrigatória")
    
    # Para MVP, usa chat global
    # TODO: Migrar para sessões isoladas por usuário
    response = chat.chat(message)
    return {"response": response}


@app.post("/load-clients")
async def load_clients(current_user: str = Depends(get_current_user)):
    """Carrega todos os clientes no contexto"""
    chat.load_directory(str(CLIENTI_DIR))
    return {"message": "✅ Tutti i clienti caricati! Ora puoi farmi domande su di loro."}


@app.post("/search-client")
async def search_client(
    request: dict,
    current_user: str = Depends(get_current_user)
):
    """Busca cliente por nome"""
    name = request.get("name", "")
    if not name:
        raise HTTPException(status_code=400, detail="Nome é obrigatório")
    
    result = chat.search_client(str(CLIENTI_DIR), name)
    return {"message": str(result)}


@app.post("/test-network-path")
async def test_network_path(
    request: dict,
    current_user: str = Depends(require_admin)
):
    """DEPRECATED: Removido por segurança"""
    raise HTTPException(
        status_code=410,
        detail="Esta funcionalidade foi removida por segurança. Use CLIENTI_DIR no servidor."
    )


@app.post("/set-network-path")
async def set_network_path(
    request: dict,
    current_user: str = Depends(require_admin)
):
    """DEPRECATED: Removido por segurança"""
    raise HTTPException(
        status_code=410,
        detail="Esta funcionalidade foi removida por segurança. Use CLIENTI_DIR no servidor."
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
