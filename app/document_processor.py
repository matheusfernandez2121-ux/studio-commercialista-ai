"""Processamento de documentos - extração de texto e classificação"""
import pdfplumber
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import sys
import json

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.config import ALLOWED_FILE_TYPES
from classifier import DocumentClassifier
from app.database import get_db


class DocumentProcessor:
    """Processa documentos: extrai texto, classifica e indexa"""
    
    def __init__(self):
        self.db = get_db()
        self.classifier = DocumentClassifier()
    
    def extract_text_pdf(self, file_path: str) -> Tuple[str, List[Dict]]:
        """Extrai texto de PDF página a página"""
        pages = []
        full_text = ""
        
        try:
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages, 1):
                    page_text = page.extract_text() or ""
                    pages.append({
                        'page_number': i,
                        'text': page_text,
                        'has_text': len(page_text.strip()) > 0
                    })
                    full_text += page_text + "\n"
        except Exception as e:
            return "", [{'error': str(e), 'page_number': 0}]
        
        return full_text, pages
    
    def extract_text_excel(self, file_path: str) -> str:
        """Extrai texto de Excel"""
        try:
            df = pd.read_excel(file_path)
            return df.to_string()
        except Exception as e:
            return f"Erro ao ler Excel: {e}"
    
    def extract_text_text(self, file_path: str) -> str:
        """Extrai texto de arquivos de texto"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            return f"Erro ao ler arquivo: {e}"
    
    def extract_text(self, file_path: str) -> Tuple[str, List[Dict], Optional[str]]:
        """
        Extrai texto de arquivo.
        Retorna: (texto_completo, paginas, erro)
        """
        path = Path(file_path)
        ext = path.suffix.lower()
        
        if ext == ".pdf":
            text, pages = self.extract_text_pdf(file_path)
            # Verificar se PDF tem texto
            has_text = any(p.get('has_text', False) for p in pages)
            if not has_text:
                return "", pages, "PDF sem texto extraível (pode ser escaneado)"
            return text, pages, None
        
        elif ext in [".xlsx", ".xls"]:
            text = self.extract_text_excel(file_path)
            if "Erro" in text:
                return "", [], text
            return text, [{'page_number': 1, 'text': text, 'has_text': True}], None
        
        elif ext in [".txt", ".md", ".csv"]:
            text = self.extract_text_text(file_path)
            if "Erro" in text:
                return "", [], text
            return text, [{'page_number': 1, 'text': text, 'has_text': True}], None
        
        else:
            return "", [], f"Formato não suportado: {ext}"
    
    def process_document(self, doc_id: int) -> Dict:
        """
        Processa documento: extrai texto, classifica e indexa.
        Retorna resultado do processamento.
        """
        doc = self.db.get_document(doc_id)
        if not doc:
            return {"error": "Documento não encontrado"}
        
        file_path = doc['file_path']
        
        # Atualizar status
        self.db.update_document_status(doc_id, 'processing')
        
        try:
            # Extrair texto
            text, pages, error = self.extract_text(file_path)
            
            if error:
                self.db.update_document_status(doc_id, 'error', error)
                return {
                    "success": False,
                    "error": error,
                    "doc_id": doc_id
                }
            
            # Salvar páginas no banco
            for page in pages:
                if 'text' in page:
                    self.db.add_page(doc_id, page['page_number'], page['text'])
            
            # Classificar documento
            if len(text.strip()) >= 10:
                classification = self.classifier.classify_document(text)
                extracted_fields = classification.get('rilevamenti', {})
                
                # Normalizar classificação
                classification_normalized = {
                    'categoria': classification.get('categoria', 'altro'),
                    'confidenza': classification.get('confidenza', 0.0),
                    'motivazione': classification.get('motivazione', ''),
                    'rilevamenti': extracted_fields
                }
                
                self.db.update_classification(doc_id, classification_normalized, extracted_fields)
                self.db.update_document_status(doc_id, 'completed')
                
                return {
                    "success": True,
                    "doc_id": doc_id,
                    "classification": classification_normalized,
                    "pages": len(pages),
                    "text_length": len(text)
                }
            else:
                self.db.update_document_status(doc_id, 'error', 'Documento vazio ou ilegível')
                return {
                    "success": False,
                    "error": "Documento vazio ou ilegível",
                    "doc_id": doc_id
                }
        
        except Exception as e:
            self.db.update_document_status(doc_id, 'error', str(e))
            return {
                "success": False,
                "error": str(e),
                "doc_id": doc_id
            }
    
    def process_upload(self, file_path: str, client_name: str, 
                      original_filename: str) -> Dict:
        """
        Processa upload: salva arquivo, adiciona ao banco e processa.
        Retorna resultado completo.
        """
        path = Path(file_path)
        
        # Adicionar ao banco
        doc_id = self.db.add_document(
            client_name=client_name,
            filename=original_filename,
            file_path=str(file_path),
            file_type=path.suffix.lower(),
            file_size=path.stat().st_size
        )
        
        # Processar documento
        result = self.process_document(doc_id)
        
        return {
            "doc_id": doc_id,
            "client_name": client_name,
            "filename": original_filename,
            **result
        }
    
    def search_in_client_documents(self, client_name: str, query: str, 
                                  limit: int = 5) -> List[Dict]:
        """
        Busca texto nos documentos de um cliente.
        Retorna trechos relevantes com arquivo e página.
        """
        # Buscar no FTS
        results = self.db.search_documents(query, client_name, limit)
        
        # Enriquecer com informações de página
        enriched_results = []
        for result in results:
            doc_id = result['document_id']
            page_number = result.get('page_number')
            
            # Obter página específica se disponível
            if page_number:
                pages = self.db.get_document_pages(doc_id)
                page_content = next(
                    (p['text_content'] for p in pages if p['page_number'] == page_number),
                    result.get('text_content', '')
                )
            else:
                page_content = result.get('text_content', '')
            
            enriched_results.append({
                'document_id': doc_id,
                'filename': result['filename'],
                'client_name': result['client_name'],
                'page_number': page_number,
                'text_content': page_content,
                'rank': result.get('rank', 0)
            })
        
        return enriched_results
    
    def get_client_context(self, client_name: str) -> str:
        """
        Obtém contexto de todos os documentos de um cliente.
        Usado para inicializar chat com documentos do cliente.
        """
        docs = self.db.get_documents_by_client(client_name)
        context_parts = []
        
        for doc in docs:
            if doc['processing_status'] == 'completed':
                pages = self.db.get_document_pages(doc['id'])
                for page in pages:
                    context_parts.append(
                        f"=== {doc['filename']} (Página {page['page_number']}) ===\n"
                        f"{page['text_content']}\n"
                    )
        
        return "\n".join(context_parts)


# Instância global
_processor_instance = None

def get_processor() -> DocumentProcessor:
    """Retorna instância global do processador"""
    global _processor_instance
    if _processor_instance is None:
        _processor_instance = DocumentProcessor()
    return _processor_instance
