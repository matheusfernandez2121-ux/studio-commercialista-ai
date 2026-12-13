# Plano de Limpeza do Histórico Git

## ⚠️ AVISO IMPORTANTE

**NÃO EXECUTAR SEM APROVAÇÃO EXPRESSA DO USUÁRIO**

Este plano requer force-push e reescrita de histórico, o que impactará todos os colaboradores.

---

## Paths Afetados no Histórico

Os seguintes arquivos contêm dados identificáveis (nomes, códigos fiscais, emails, telefones):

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

**Commits afetados:**
- `e0d3573` - Commit inicial com dados identificáveis
- `4b3a244` - Commit atual (já removeu os arquivos do working tree)

---

## Opção 1: git filter-repo (RECOMENDADO)

**Vantagens:**
- Mais rápido que filter-branch
- Melhor suporte para repositórios grandes
- Remove arquivos de TODO o histórico
- Preserva estrutura de commits

**Pré-requisitos:**
```bash
pip install git-filter-repo
```

**Comandos:**

```bash
# 1. Fazer backup completo do repositório
cd C:\Users\mathe\Documents
cp -r triagem-docs triagem-docs-backup-$(date +%Y%m%d)

# 2. Navegar para o repositório
cd triagem-docs

# 3. Criar arquivo de paths a remover
cat > paths-to-remove.txt << 'EOF'
clienti/
test_docs/
EOF

# 4. Executar git filter-repo
# Remove os paths de TODO o histórico
git filter-repo --path clientes/ --path test_docs/ --invert-paths

# 5. Verificar se paths foram removidos
git log --all --oneline -- "clienti/*" "test_docs/*"
# Deve retornar vazio

# 6. Limpar refs órfãos
git reflog expire --expire=now --all
git gc --prune=now --aggressive

# 7. Verificar tamanho do repositório
git count-objects -vH

# 8. FORCE-PUSH (REQUER APROVAÇÃO)
git push --force --all origin
git push --force --tags origin
```

---

## Opção 2: git filter-branch (alternativa)

**Vantagens:**
- Não requer instalação adicional
- Funciona em Git antigo

**Desvantagens:**
- Mais lento
- Pode ser instável em repositórios grandes

**Comandos:**

```bash
# 1. Fazer backup completo do repositório
cd C:\Users\mathe\Documents
cp -r triagem-docs triagem-docs-backup-$(date +%Y%m%d)

# 2. Navegar para o repositório
cd triagem-docs

# 3. Criar branch de backup
git branch backup-before-cleanup

# 4. Executar filter-branch
git filter-branch --force --index-filter \
  'git rm -rf --cached --ignore-unmatch clienti test_docs' \
  --prune-empty --tag-name-filter cat -- --all

# 5. Limpar refs órfãos
git reflog expire --expire=now --all
git gc --prune=now --aggressive

# 6. Verificar se paths foram removidos
git log --all --oneline -- "clienti/*" "test_docs/*"
# Deve retornar vazio

# 7. FORCE-PUSH (REQUER APROVAÇÃO)
git push --force --all origin
git push --force --tags origin
```

---

## Opção 3: Manter histórico (se dados são sintéticos)

**Quando usar:**
- Se os dados são realmente sintéticos (não são pessoas reais)
- Se o repositório será tornado privado
- Se não há risco de vazamento

**Ações:**
```bash
# 1. Tornar repositório privado no GitHub
# Settings → Danger Zone → Change visibility → Private

# 2. Documentar que dados são de teste
# Adicionar nota no README

# 3. Não executar limpeza de histórico
```

---

## Impacto para Colaboradores

### Antes da limpeza:
- Todos os colaboradores devem fazer push de trabalho pendente
- Comunicar data/hora da limpeza
- Pausar merges e PRs

### Durante a limpeza:
- Repositório fica indisponível (force-push)
- Histórico é reescrito

### Após a limpeza:
Todos os colaboradores devem executar:

```bash
# 1. Fazer backup local
git clone https://github.com/matheusfernandez2121-ux/studio-commercialista-ai.git triagem-docs-new
cd triagem-docs-new

# OU se preferir manter diretório atual:
cd triagem-docs
git fetch origin
git reset --hard origin/main

# 2. Deletar branches locais antigas
git branch -D $(git branch | grep -v "main\|fase0-seguranca")

# 3. Deletar tags antigas
git tag -l | xargs git tag -d

# 4. Limpar refs
git reflog expire --expire=now --all
git gc --prune=now --aggressive

# 5. Verificar se está sincronizado
git status
git log --oneline -5
```

---

## Verificação Pós-Limpeza

```bash
# 1. Verificar se paths não existem mais no histórico
git log --all --oneline -- "clienti/*" "test_docs/*"
# Deve retornar vazio

# 2. Verificar commits
git log --oneline --all
# Deve mostrar apenas commits com paths limpos

# 3. Verificar working tree
git status
# Deve estar limpo

# 4. Verificar tamanho
git count-objects -vH
# Deve ser menor que antes

# 5. Testar aplicação
python web_app.py
# Deve funcionar normalmente
```

---

## Rollback (se necessário)

Se algo der errado, restaurar do backup:

```bash
# 1. Deletar repositório atual
cd C:\Users\mathe\Documents
rm -rf triagem-docs

# 2. Restaurar backup
mv triagem-docs-backup-YYYYMMDD triagem-docs
cd triagem-docs

# 3. Force-push backup
git push --force --all origin
git push --force --tags origin
```

---

## Recomendação

**Para este projeto:**
1. **Se os dados são sintéticos:** Usar Opção 3 (manter histórico, tornar privado)
2. **Se há risco real:** Usar Opção 1 (git filter-repo) com backup completo
3. **NÃO usar Opção 2** a menos que git-filter-repo não esteja disponível

**Justificativa:**
- Dados são de teste (nomes comuns, códigos fiscais genéricos)
- Repositório será privado durante saneamento
- Force-push impacta colaboradores
- git filter-repo é mais seguro e rápido

---

## Checklist de Execução

- [ ] Backup completo do repositório
- [ ] Comunicar equipe sobre limpeza
- [ ] Pausar merges e PRs
- [ ] Executar limpeza (Opção 1 ou 2)
- [ ] Verificar remoção de paths
- [ ] Force-push para origin
- [ ] Comunicar equipe para atualizar clones
- [ ] Verificar aplicação funciona
- [ ] Documentar limpeza no README

---

**Status:** ⏳ Aguardando aprovação para execução
