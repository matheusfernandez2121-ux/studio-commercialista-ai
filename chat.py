import ollama
import pdfplumber
import pandas as pd
import shutil
from pathlib import Path
from typing import List, Dict, Optional
import os
import sys

# Adicionar path para imports relativos
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.security import validate_file_path, sanitize_filename, generate_safe_filename
from app.database import get_db
from app.document_processor import get_processor


class DocumentChat:
    """Chat com IA que pode ler documentos do seu PC"""

    def __init__(self, model: str = "qwen2.5:3b", clienti_dir: str = None, upload_dir: str = None):
        self.model = model
        self.document_context = ""
        self.conversation_history = []
        self.clienti_dir = Path(clienti_dir or str(Path(__file__).parent / "clienti")).resolve()
        self.upload_dir = Path(upload_dir or str(Path(__file__).parent / "uploads")).resolve()
        self.upload_dir.mkdir(exist_ok=True)
        self.db = get_db()
        self.processor = get_processor()
        self.current_client = None  # Cliente selecionado para contexto

    def read_file(self, file_path: str) -> str:
        """Lê o conteúdo de um arquivo"""
        path = Path(file_path)
        ext = path.suffix.lower()

        if ext == ".pdf":
            text = ""
            try:
                with pdfplumber.open(file_path) as pdf:
                    for page in pdf.pages:
                        text += page.extract_text() + "\n"
                return text
            except Exception as e:
                return f"Erro ao ler PDF: {e}"

        elif ext in [".xlsx", ".xls"]:
            try:
                df = pd.read_excel(file_path)
                return df.to_string()
            except Exception as e:
                return f"Erro ao ler Excel: {e}"

        elif ext in [".txt", ".md", ".csv"]:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                return f"Erro ao ler arquivo: {e}"

        else:
            return f"Formato não suportado: {ext}"

    def load_document(self, file_path: str) -> bool:
        """Carrega um documento no contexto"""
        try:
            # Validar caminho
            path = Path(file_path).resolve()
            
            # Verificar se está dentro de diretórios permitidos
            if not (str(path).startswith(str(self.clienti_dir)) or 
                    str(path).startswith(str(self.upload_dir))):
                print(f"❌ Acesso negado: {file_path}")
                return False
            
            if not path.exists():
                print(f"❌ Arquivo não encontrado: {file_path}")
                return False

            print(f"📂 Lendo arquivo: {file_path}")
            content = self.read_file(str(path))

            if not content or len(content.strip()) < 10:
                print("❌ Arquivo vazio ou ilegível")
                return False

            self.document_context = content
            print(f"✅ Documento carregado ({len(content)} caracteres)")
            return True
        except Exception as e:
            print(f"❌ Erro ao carregar documento: {e}")
            return False

    def load_directory(self, dir_path: str) -> List[str]:
        """Carrega todos os documentos de um diretório (incluindo subpastas)"""
        try:
            # Validar caminho
            path = Path(dir_path).resolve()
            
            # Verificar se está dentro de diretórios permitidos
            if not (str(path).startswith(str(self.clienti_dir)) or 
                    str(path).startswith(str(self.upload_dir))):
                print(f"❌ Acesso negado: {dir_path}")
                return []
            
            if not path.exists():
                print(f"❌ Diretório não encontrado: {dir_path}")
                return []

            supported = [".pdf", ".xlsx", ".xls", ".txt", ".md", ".csv"]
            files = []

            # Buscar arquivos recursivamente (incluindo subpastas)
            for item in path.rglob("*"):
                if item.is_file() and item.suffix.lower() in supported:
                    # Validar cada arquivo
                    try:
                        item_resolved = item.resolve()
                        if (str(item_resolved).startswith(str(self.clienti_dir)) or 
                            str(item_resolved).startswith(str(self.upload_dir))):
                            files.append(item_resolved)
                    except Exception:
                        continue

            print(f"📂 Encontrados {len(files)} arquivos")

            all_content = ""
            for file in files:
                print(f"   Lendo: {file.relative_to(path)}")
                content = self.read_file(str(file))
                all_content += f"\n\n=== ARQUIVO: {file.relative_to(path)} ===\n{content}\n"

            self.document_context = all_content
            print(f"✅ {len(files)} documentos carregados ({len(all_content)} caracteres)")
            return [str(f) for f in files]
        except Exception as e:
            print(f"❌ Erro ao carregar diretório: {e}")
            return []

    def chat(self, user_message: str) -> str:
        """Envia mensagem para a IA e retorna resposta"""

        # Construir prompt com contexto
        system_prompt = """Você é um assistente de contabilidade para um estúdio commercialista na Itália.
Você pode responder em português ou italiano.
Quando analisar documentos, seja preciso e cite os dados."""

        messages = [
            {"role": "system", "content": system_prompt}
        ]

        # Adicionar contexto do documento se existir
        if self.document_context:
            messages.append({
                "role": "system",
                "content": f"""DADOS DOS DOCUMENTOS DO CLIENTE {self.current_client}:
{self.document_context}

INSTRUÇÕES IMPORTANTES:
1. Os dados acima são REAIS e foram extraídos dos documentos do cliente
2. Quando o usuário perguntar sobre documentos, USE OS DADOS ACIMA
3. Cite o arquivo e página quando possível
4. Se não encontrar informação, diga claramente que não foi encontrada
5. NÃO invente dados fiscais ou informações não presentes nos documentos"""
            })

        # Adicionar histórico da conversa
        messages.extend(self.conversation_history)

        # Adicionar mensagem atual
        messages.append({"role": "user", "content": user_message})

        try:
            response = ollama.chat(model=self.model, messages=messages)
            assistant_message = response["message"]["content"]

            # Salvar no histórico
            self.conversation_history.append({"role": "user", "content": user_message})
            self.conversation_history.append({"role": "assistant", "content": assistant_message})

            # Manter apenas as últimas 10 mensagens
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]

            return assistant_message

        except Exception as e:
            return f"Erro: {str(e)}"

    def clear_context(self):
        """Limpa o contexto e histórico"""
        self.document_context = ""
        self.conversation_history = []
        self.current_client = None
        print("🧹 Contexto limpo")

    def clear_history(self):
        """Limpa apenas o histórico da conversa"""
        self.conversation_history = []
        print("🧹 Histórico limpo")

    def set_client_context(self, client_name: str) -> bool:
        """
        Define cliente para contexto do chat.
        Carrega documentos do cliente no contexto.
        """
        # Verificar se cliente existe
        client_path = self.clienti_dir / client_name
        if not client_path.exists():
            return False
        
        self.current_client = client_name
        
        # Carregar contexto dos documentos do cliente
        context = self.processor.get_client_context(client_name)
        self.document_context = context
        
        # Limpar histórico ao trocar de cliente
        self.conversation_history = []
        
        return True

    def clear_client_context(self):
        """Limpa contexto de cliente específico"""
        self.current_client = None
        self.document_context = ""
        self.conversation_history = []

    def search_client_documents(self, query: str, limit: int = 5) -> List[Dict]:
        """
        Busca nos documentos do cliente atual.
        Retorna trechos relevantes.
        """
        if not self.current_client:
            return []
        
        return self.processor.search_in_client_documents(
            self.current_client, query, limit
        )

    def get_client_info(self) -> Optional[Dict]:
        """Retorna informações do cliente atual"""
        if not self.current_client:
            return None
        
        docs = self.db.get_documents_by_client(self.current_client)
        return {
            "client_name": self.current_client,
            "document_count": len(docs),
            "documents": docs
        }

    def search_client(self, client_dir: str, name: str) -> Dict:
        """Busca cliente por nome na pasta clienti"""
        try:
            # Validar caminho
            clienti_path = Path(client_dir).resolve()
            
            # Verificar se está dentro de diretórios permitidos
            if not str(clienti_path).startswith(str(self.clienti_dir)):
                return {"error": "Acesso negado: diretório fora dos permitidos"}
            
            if not clienti_path.exists():
                return {"error": f"Pasta {client_dir} não encontrada"}

            results = []
            for folder in clienti_path.iterdir():
                if folder.is_dir():
                    # Validar pasta
                    try:
                        folder_resolved = folder.resolve()
                        if not str(folder_resolved).startswith(str(self.clienti_dir)):
                            continue
                    except Exception:
                        continue
                    
                    # Verificar se o nome está no nome da pasta
                    if name.lower() in folder.name.lower():
                        # Ler arquivo do cliente
                        client_file = folder / "cliente.txt"
                        if client_file.exists():
                            content = self.read_file(str(client_file))
                            results.append({
                                "folder": folder.name,
                                "path": str(folder),
                                "content": content
                            })

            return {"results": results}
        except Exception as e:
            return {"error": f"Erro ao buscar cliente: {e}"}

    def rename_folder(self, old_path: str, new_name: str) -> bool:
        """Renomeia uma pasta"""
        try:
            old = Path(old_path).resolve()
            
            # Verificar se está dentro de diretórios permitidos
            if not str(old).startswith(str(self.clienti_dir)):
                print(f"❌ Acesso negado: {old_path}")
                return False
            
            if not old.exists():
                print(f"❌ Pasta não encontrada: {old_path}")
                return False

            # Sanitizar novo nome
            safe_new_name = sanitize_filename(new_name)
            if not safe_new_name or safe_new_name == "unnamed_file":
                print(f"❌ Nome inválido: {new_name}")
                return False

            new_path = old.parent / safe_new_name
            
            # Validar novo caminho
            try:
                validate_file_path(new_path, self.clienti_dir)
            except ValueError as e:
                print(f"❌ {e}")
                return False

            try:
                old.rename(new_path)
                print(f"✅ Pasta renomeada: {old.name} → {safe_new_name}")
                return True
            except Exception as e:
                print(f"❌ Erro ao renomear: {e}")
                return False
        except Exception as e:
            print(f"❌ Erro ao renomear: {e}")
            return False


def main():
    print("=" * 60)
    print("🤖 CHAT IA - Studio Commercialista")
    print("=" * 60)
    print("\nComandos especiais:")
    print("  /arquivo <caminho>    - Carrega um documento")
    print("  /pasta <caminho>      - Carrega todos os arquivos de uma pasta")
    print("  /buscar <nome>        - Busca cliente pelo nome na pasta clienti")
    print("  /renomear <antigo> <novo> - Renomeia pasta de cliente")
    print("  /clientes             - Carrega todos os clientes")
    print("  /limpar              - Limpa contexto e histórico")
    print("  /sair                - Sair")
    print()

    # Caminho padrão da pasta clientes
    CLIENTI_DIR = str(Path(__file__).parent / "clienti")

    chat = DocumentChat()

    while True:
        try:
            user_input = input("\nVocê: ").strip()

            if not user_input:
                continue

            if user_input.lower() == "/sair":
                print("👋 Até logo!")
                break

            elif user_input.lower() == "/limpar":
                chat.clear_context()
                continue

            elif user_input.startswith("/arquivo "):
                file_path = user_input[9:].strip().strip('"')
                chat.load_document(file_path)
                continue

            elif user_input.startswith("/pasta "):
                dir_path = user_input[7:].strip().strip('"')
                chat.load_directory(dir_path)
                continue

            elif user_input == "/ajuda":
                print("\nComandos:")
                print("  /arquivo <caminho>    - Carrega um documento")
                print("  /pasta <caminho>      - Carrega todos os arquivos de uma pasta")
                print("  /buscar <nome>        - Busca cliente pelo nome")
                print("  /renomear <antigo> <novo> - Renomeia pasta")
                print("  /clientes             - Carrega todos os clientes")
                print("  /limpar              - Limpa contexto e histórico")
                print("  /sair                - Sair")
                continue

            elif user_input.startswith("/buscar "):
                name = user_input[8:].strip()
                print(f"🔍 Buscando cliente: {name}")
                result = chat.search_client(CLIENTI_DIR, name)

                if "error" in result:
                    print(f"❌ {result['error']}")
                elif not result["results"]:
                    print("❌ Nenhum cliente encontrado")
                else:
                    for r in result["results"]:
                        print(f"\n📁 {r['folder']}")
                        print(f"   Caminho: {r['path']}")
                        # Carregar no contexto para perguntas
                        chat.document_context = r['content']
                        response = chat.chat(f"Qual é o codice fiscale deste cliente?")
                        print(f"   {response}")
                continue

            elif user_input.startswith("/renomear "):
                parts = user_input[10:].strip().split()
                if len(parts) != 2:
                    print("❌ Uso: /renomear <nome_antigo> <nome_novo>")
                    continue
                old_name, new_name = parts
                old_path = Path(CLIENTI_DIR) / old_name
                chat.rename_folder(str(old_path), new_name)
                continue

            elif user_input == "/clientes":
                print(f"📂 Carregando todos os clientes de {CLIENTI_DIR}")
                chat.load_directory(CLIENTI_DIR)
                continue

            # Chat normal
            print("⏳ Processando...")
            response = chat.chat(user_input)
            print(f"\n🤖 IA: {response}")

        except KeyboardInterrupt:
            print("\n\n👋 Até logo!")
            break
        except Exception as e:
            print(f"\n❌ Erro: {e}")


if __name__ == "__main__":
    main()
