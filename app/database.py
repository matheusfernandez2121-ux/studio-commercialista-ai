"""Database SQLite para metadados de documentos e índice textual"""
import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.config import CLIENTI_DIR, UPLOAD_DIR


class DocumentDB:
    """Gerencia banco de dados SQLite para documentos"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = str(Path(__file__).parent.parent / "documents.db")
        
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()
    
    def _init_db(self):
        """Inicializa tabelas do banco"""
        cursor = self.conn.cursor()
        
        # Tabela de documentos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT,
                file_size INTEGER,
                upload_date TEXT,
                processing_status TEXT DEFAULT 'pending',
                classification TEXT,
                extracted_fields TEXT,
                review_status TEXT DEFAULT 'pending',
                error_message TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabela de páginas de documentos (para PDF)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS document_pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                page_number INTEGER NOT NULL,
                text_content TEXT,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            )
        """)
        
        # Índice FTS5 para busca textual
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
                document_id UNINDEXED,
                page_number UNINDEXED,
                filename,
                client_name,
                text_content,
                tokenize='porter unicode61'
            )
        """)
        
        # Índice para busca rápida
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_documents_client ON documents(client_name)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(processing_status)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_pages_document ON document_pages(document_id)
        """)
        
        self.conn.commit()
    
    def add_document(self, client_name: str, filename: str, file_path: str, 
                     file_type: str = None, file_size: int = None) -> int:
        """Adiciona documento ao banco"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO documents (client_name, filename, file_path, file_type, file_size, upload_date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (client_name, filename, file_path, file_type, file_size, datetime.now().isoformat()))
        
        doc_id = cursor.lastrowid
        self.conn.commit()
        return doc_id
    
    def update_document_status(self, doc_id: int, status: str, error: str = None):
        """Atualiza status de processamento"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE documents 
            SET processing_status = ?, error_message = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (status, error, doc_id))
        self.conn.commit()
    
    def update_classification(self, doc_id: int, classification: Dict, 
                             extracted_fields: Dict = None):
        """Atualiza classificação e campos extraídos"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE documents 
            SET classification = ?, extracted_fields = ?, review_status = 'pending', updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (json.dumps(classification), json.dumps(extracted_fields or {}), doc_id))
        self.conn.commit()
    
    def confirm_review(self, doc_id: int):
        """Marca documento como revisado"""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE documents 
            SET review_status = 'confirmed', updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (doc_id,))
        self.conn.commit()
    
    def add_page(self, doc_id: int, page_number: int, text: str):
        """Adiciona página de documento"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO document_pages (document_id, page_number, text_content)
            VALUES (?, ?, ?)
        """, (doc_id, page_number, text))
        
        # Adicionar ao índice FTS5
        doc = self.get_document(doc_id)
        if doc:
            cursor.execute("""
                INSERT INTO documents_fts (document_id, page_number, filename, client_name, text_content)
                VALUES (?, ?, ?, ?, ?)
            """, (doc_id, page_number, doc['filename'], doc['client_name'], text))
        
        self.conn.commit()
    
    def get_document(self, doc_id: int) -> Optional[Dict]:
        """Obtém documento por ID"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    
    def get_documents_by_client(self, client_name: str) -> List[Dict]:
        """Obtém todos os documentos de um cliente"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM documents 
            WHERE client_name = ? 
            ORDER BY upload_date DESC
        """, (client_name,))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_all_documents(self) -> List[Dict]:
        """Obtém todos os documentos"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM documents ORDER BY upload_date DESC")
        return [dict(row) for row in cursor.fetchall()]
    
    def search_documents(self, query: str, client_name: str = None, 
                        limit: int = 10) -> List[Dict]:
        """Busca documentos por texto usando FTS5"""
        cursor = self.conn.cursor()
        
        if client_name:
            cursor.execute("""
                SELECT d.*, fts.rank 
                FROM documents_fts fts
                JOIN documents d ON fts.document_id = d.id
                WHERE documents_fts MATCH ? AND d.client_name = ?
                ORDER BY fts.rank
                LIMIT ?
            """, (query, client_name, limit))
        else:
            cursor.execute("""
                SELECT d.*, fts.rank 
                FROM documents_fts fts
                JOIN documents d ON fts.document_id = d.id
                WHERE documents_fts MATCH ?
                ORDER BY fts.rank
                LIMIT ?
            """, (query, limit))
        
        return [dict(row) for row in cursor.fetchall()]
    
    def get_document_pages(self, doc_id: int) -> List[Dict]:
        """Obtém todas as páginas de um documento"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM document_pages 
            WHERE document_id = ? 
            ORDER BY page_number
        """, (doc_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    def delete_document(self, doc_id: int):
        """Deleta documento e dados relacionados"""
        cursor = self.conn.cursor()
        
        # Deletar do FTS
        cursor.execute("DELETE FROM documents_fts WHERE document_id = ?", (doc_id,))
        
        # Deletar páginas
        cursor.execute("DELETE FROM document_pages WHERE document_id = ?", (doc_id,))
        
        # Deletar documento
        cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        
        self.conn.commit()
    
    def get_stats(self) -> Dict:
        """Obtém estatísticas gerais"""
        cursor = self.conn.cursor()
        
        # Total de documentos
        cursor.execute("SELECT COUNT(*) as count FROM documents")
        total_docs = cursor.fetchone()['count']
        
        # Documentos por status
        cursor.execute("""
            SELECT processing_status, COUNT(*) as count 
            FROM documents 
            GROUP BY processing_status
        """)
        status_counts = {row['processing_status']: row['count'] for row in cursor.fetchall()}
        
        # Documentos por cliente
        cursor.execute("""
            SELECT client_name, COUNT(*) as count 
            FROM documents 
            GROUP BY client_name
        """)
        client_counts = {row['client_name']: row['count'] for row in cursor.fetchall()}
        
        return {
            'total_documents': total_docs,
            'status_counts': status_counts,
            'client_counts': client_counts
        }
    
    def close(self):
        """Fecha conexão com banco"""
        self.conn.close()


# Instância global
_db_instance = None

def get_db() -> DocumentDB:
    """Retorna instância global do banco"""
    global _db_instance
    if _db_instance is None:
        _db_instance = DocumentDB()
    return _db_instance
