# Triagem Documentos - IA para Studio Commercialista

Sistema de IA conversacional para gerenciar documentos e clientes usando Ollama (modelo local).

## Instalação

1. **Instalar Ollama**: Baixe em https://ollama.com e instale
2. **Baixar modelo**: `ollama pull qwen2.5:3b` (se tiver mais RAM, pode usar `qwen2.5:7b`)
3. **Ativar ambiente virtual**:
   ```bash
   cd triagem-docs
   venv\Scripts\activate
   ```
4. **Instalar dependências**:
   ```bash
   pip install -r requirements.txt
   ```

## Uso

### Interface Web (Recomendado - Layout Moderno)
```bash
pip install fastapi uvicorn python-multipart
python web_app.py
```
Depois abra no navegador: http://localhost:8000

**Funcionalidades da web:**
- Chat conversacional com design moderno
- Botões para carregar clientes e documentos
- Busca de cliente por nome
- Upload de arquivos
- Estatísticas em tempo real

### Chat Interativo (Terminal)
```bash
python chat.py
```

**Comandos do chat:**
- `/arquivo <caminho>` - Carrega um documento específico
- `/pasta <caminho>` - Carrega todos os arquivos de uma pasta
- `/buscar <nome>` - Busca cliente pelo nome na pasta `clienti`
- `/renomear <antigo> <novo>` - Renomeia pasta de cliente
- `/clientes` - Carrega todos os clientes de uma vez
- `/limpar` - Limpa contexto e histórico
- `/sair` - Sair

**Exemplos de perguntas:**
```
Você: /clientes
Você: Qual é o codice fiscale do Mario?
Você: Quem mora em Roma?
Você: Liste todos os clientes com suas datas de nascimento
Você: Qual é o telefone da Elena?
Você: Qual é o total das faturas?
```

### Classificador Automático
```bash
python classifier.py
```

### Interface Interativa de Classificação
```bash
python interactive.py
```

## Estrutura de Clientes

A pasta `clienti/` contém subpastas para cada cliente:
```
clienti/
├── Mario_Rossi/
│   └── cliente.txt
├── Giuseppe_Bianchi/
│   └── cliente.txt
├── Anna_Verdi/
│   └── cliente.txt
├── Marco_Neri/
│   └── cliente.txt
└── Elena_Ferrari/
    └── cliente.txt
```

Cada arquivo `cliente.txt` contém:
- Nome e Cognome
- Data di nascita
- Località
- Codice Fiscale
- Telefono
- Email
- P.IVA

## Categorias de Documentos

- **fattura**: Fattura elettronica o cartacea
- **ricevuta**: Ricevuta di pagamento
- **f24**: Modello F24 per pagamenti tributari
- **bilancio**: Bilancio o rendiconto
- **contratto**: Contratto di affitto, fornitura, ecc.
- **altro**: Altro tipo di documento

## Formatos Suportados

- PDF (texto)
- Excel (.xlsx, .xls)
- Texto (.txt, .md, .csv)

## Limitações

- PDFs com texto: funcionam bem
- PDFs escaneados/fotos: precisam de OCR (não implementado ainda)

## Próximos passos

- [ ] Adicionar OCR para PDFs escaneados
- [ ] Interface web
- [ ] Integração com sistema de arquivos de rede
- [ ] Sistema de autenticação
- [ ] Banco de dados para clientes
