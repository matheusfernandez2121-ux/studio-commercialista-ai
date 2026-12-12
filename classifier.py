import ollama
import pdfplumber
import pandas as pd
import json
from pathlib import Path
from typing import Dict, List, Optional

class DocumentClassifier:
    """Classifica documentos de contabilidade usando Ollama"""

    def __init__(self, model: str = "qwen2.5:3b"):
        self.model = model

    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """Extrai texto de um PDF"""
        text = ""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    text += page.extract_text() + "\n"
        except Exception as e:
            print(f"Erro ao ler PDF: {e}")
            return ""
        return text

    def extract_text_from_excel(self, excel_path: str) -> str:
        """Extrai texto de um Excel"""
        try:
            df = pd.read_excel(excel_path)
            return df.to_string()
        except Exception as e:
            print(f"Erro ao ler Excel: {e}")
            return ""

    def classify_document(self, text: str) -> Dict:
        """Classifica o documento usando Ollama"""
        prompt = f"""
Analisa il seguente documento contabile e classificalo. Rispondi SOLO in formato JSON valido.

Documento:
{text[:4000]}

Classifica in una di queste categorie:
- fattura (fattura elettronica o cartacea)
- ricevuta (ricevuta di pagamento)
- f24 (modello F24 per pagamenti tributari)
- bilancio (bilancio o rendiconto)
- contratto (contratto di affitto, fornitura, ecc.)
- altro (altro tipo di documento)

Il JSON deve avere questa struttura:
{{
  "categoria": "categoria",
  "confidenza": 0.95,
  "motivazione": "breve spiegazione",
  "rilevamenti": {{
    "importo": "123.45",
    "data": "DD/MM/YYYY",
    "partita_iva": "12345678901",
    "ragione_sociale": "Nome Azienda"
  }}
}}

Se non riesci a trovare un campo, usa null per il valore.
"""

        try:
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                format="json"
            )
            result = json.loads(response["message"]["content"])
            return result
        except Exception as e:
            print(f"Errore nella classificazione: {e}")
            return {
                "categoria": "altro",
                "confidenza": 0.0,
                "motivazione": f"Errore: {str(e)}",
                "rilevamenti": {}
            }

    def process_file(self, file_path: str) -> Dict:
        """Processa un singolo file"""
        path = Path(file_path)
        ext = path.suffix.lower()

        # Estrai testo
        if ext == ".pdf":
            text = self.extract_text_from_pdf(file_path)
        elif ext in [".xlsx", ".xls"]:
            text = self.extract_text_from_excel(file_path)
        else:
            return {
                "file": file_path,
                "errore": "Formato non supportato"
            }

        if not text or len(text.strip()) < 10:
            return {
                "file": file_path,
                "errore": "Documento vuoto o illeggibile"
            }

        # Classifica
        result = self.classify_document(text)
        result["file"] = file_path
        return result

    def process_directory(self, dir_path: str) -> List[Dict]:
        """Processa tutti i documenti in una directory"""
        results = []
        path = Path(dir_path)

        supported_extensions = [".pdf", ".xlsx", ".xls"]

        for file in path.iterdir():
            if file.is_file() and file.suffix.lower() in supported_extensions:
                print(f"Elaborazione: {file.name}")
                result = self.process_file(str(file))
                results.append(result)

        return results


if __name__ == "__main__":
    # Test
    classifier = DocumentClassifier()

    # Esempio di test con testo
    test_text = """
FATTURA ELETTRONICA
Numero: 12345
Data: 15/11/2024
Partita IVA: IT12345678901
Ragione Sociale: Mario Rossi S.r.l.
Importo totale: € 1.250,00
"""

    print("Test di classificazione:")
    print(test_text)
    result = classifier.classify_document(test_text)
    print(json.dumps(result, indent=2, ensure_ascii=False))
