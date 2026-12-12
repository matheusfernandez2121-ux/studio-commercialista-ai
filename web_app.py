from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import uvicorn
import shutil
from chat import DocumentChat
from classifier import DocumentClassifier
import json
from datetime import datetime, timedelta
import subprocess
import os

app = FastAPI(title="Studio Commercialista AI")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pasta de clientes - pode ser local ou rede
CLIENTI_DIR = Path(__file__).parent / "clienti"
UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

# Credenciais de rede (em produção, usar variáveis de ambiente ou sistema seguro)
NETWORK_CREDENTIALS = {}

chat = DocumentChat(clienti_dir=str(CLIENTI_DIR), upload_dir=str(UPLOAD_DIR))
classifier = DocumentClassifier()

def mount_network_drive(network_path: str, username: str = None, password: str = None) -> bool:
    """Monta unidade de rede no Windows com credenciais"""
    try:
        if username and password:
            # Usa net use para montar com credenciais
            cmd = f'net use {network_path} /user:{username} {password}'
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            return result.returncode == 0
        else:
            # Tenta acessar sem credenciais (pode funcionar se já estiver autenticado)
            return os.path.exists(network_path)
    except Exception as e:
        print(f"Erro ao montar rede: {e}")
        return False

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

# Endpoints de rede


# Endpoints de rede
@app.post("/test-network-path")
async def test_network_path(request: dict):
    """Testa conexão com caminho de rede"""
    network_path = request.get("network_path", "")
    username = request.get("username", "")
    password = request.get("password", "")
    
    if not network_path:
        return {"success": False, "message": "Caminho de rede não informado"}
    
    # Salva credenciais para uso futuro
    if username and password:
        NETWORK_CREDENTIALS[network_path] = {"username": username, "password": password}
    
    success = mount_network_drive(network_path, username, password)
    
    if success:
        return {"success": True, "message": f"✅ Conexão bem-sucedida com {network_path}"}
    else:
        return {"success": False, "message": f"❌ Falha ao conectar com {network_path}. Verifique credenciais."}

@app.post("/set-network-path")
async def set_network_path(request: dict):
    """Define o caminho de rede para a pasta de clientes"""
    global CLIENTI_DIR, chat
    network_path = request.get("network_path", "")
    
    if not network_path:
        return {"success": False, "message": "Caminho não informado"}
    
    try:
        new_path = Path(network_path)
        if not new_path.exists():
            return {"success": False, "message": f"O caminho {network_path} não existe"}
        
        CLIENTI_DIR = new_path
        chat = DocumentChat(clienti_dir=str(CLIENTI_DIR), upload_dir=str(UPLOAD_DIR))
        return {"success": True, "message": f"✅ Pasta de clientes alterada para {network_path}"}
    except Exception as e:
        return {"success": False, "message": f"❌ Erro: {str(e)}"}

@app.post("/chat")
async def chat_endpoint(request: dict):
    message = request.get("message", "")
    response = chat.chat(message)
    return {"response": response}

@app.post("/load-clients")
async def load_clients():
    chat.load_directory(str(CLIENTI_DIR))
    return {"message": "✅ Tutti i clienti caricati! Ora puoi farmi domande su di loro."}

@app.post("/search-client")
async def search_client(request: dict):
    name = request.get("name", "")
    result = chat.search_client(str(CLIENTI_DIR), name)

    if "error" in result:
        return {"message": f"❌ {result['error']}"}
    elif not result["results"]:
        return {"message": f"❌ Nessun cliente trovato con il nome '{name}'"}
    else:
        chat.document_context = result["results"][0]["content"]
        response = chat.chat(f"Qual è il codice fiscale e le informazioni principali di questo cliente?")
        return {"message": f"📁 Trovato: {result['results'][0]['folder']}\\n\\n{response}"}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    file_path = UPLOAD_DIR / file.filename
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    chat.load_document(str(file_path))
    return {"message": f"✅ File '{file.filename}' caricato con successo! Puoi farmi domande sul documento."}

@app.get("/clients-list")
async def clients_list():
    """Lista tutti i clienti"""
    if not CLIENTI_DIR.exists():
        return {"message": "❌ Cartella clienti non trovata"}

    clients = [d.name for d in CLIENTI_DIR.iterdir() if d.is_dir()]
    return {"clients": clients}

@app.post("/upload-client-doc")
async def upload_client_doc(file: UploadFile = File(...), client_name: str = Form(...)):
    client_folder = find_client_folder(client_name)
    client_path = CLIENTI_DIR / client_folder

    if not client_path.exists():
        client_path.mkdir(exist_ok=True)

    file_path = client_path / file.filename
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return {"message": f"✅ Documento '{file.filename}' aggiunto alla cartella di {client_folder}!"}

@app.post("/rename-client")
async def rename_client(request: dict):
    old_name = request.get("old_name", "")
    new_name = request.get("new_name", "")

    old_folder = find_client_folder(old_name)
    old_path = CLIENTI_DIR / old_folder
    new_folder = normalize_client_name(new_name)
    new_path = CLIENTI_DIR / new_folder

    if not old_path.exists():
        return {"message": f"❌ Cliente '{old_name}' non trovato"}

    if new_path.exists():
        return {"message": f"❌ Nome '{new_name}' già in uso"}

    try:
        old_path.rename(new_path)
        return {"message": f"✅ Cliente rinominato: {old_folder} → {new_folder}"}
    except Exception as e:
        return {"message": f"❌ Errore: {str(e)}"}

@app.post("/create-client")
async def create_client(request: dict):
    client_name = request.get("client_name", "")
    normalized_name = normalize_client_name(client_name)
    client_path = CLIENTI_DIR / normalized_name

    if client_path.exists():
        return {"message": f"❌ Cliente '{normalized_name}' già esiste"}

    try:
        client_path.mkdir(exist_ok=True)
        return {"message": f"✅ Cliente '{normalized_name}' creato con successo!"}
    except Exception as e:
        return {"message": f"❌ Errore: {str(e)}"}

@app.post("/delete-client")
async def delete_client(request: dict):
    client_name = request.get("client_name", "")
    client_folder = find_client_folder(client_name)
    client_path = CLIENTI_DIR / client_folder

    if not client_path.exists():
        return {"message": f"❌ Cliente '{client_name}' non trovato"}

    try:
        shutil.rmtree(client_path)
        return {"message": f"✅ Cliente '{client_folder}' eliminato con successo!"}
    except Exception as e:
        return {"message": f"❌ Errore: {str(e)}"}

@app.post("/delete-doc")
async def delete_doc(request: dict):
    client_name = request.get("client_name", "")
    doc_name = request.get("doc_name", "")
    client_folder = find_client_folder(client_name)
    doc_path = CLIENTI_DIR / client_folder / doc_name

    if not doc_path.exists():
        return {"message": f"❌ Documento '{doc_name}' non trovato in {client_folder}"}

    try:
        doc_path.unlink()
        return {"message": f"✅ Documento '{doc_name}' eliminato da {client_folder}"}
    except Exception as e:
        return {"message": f"❌ Errore: {str(e)}"}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
