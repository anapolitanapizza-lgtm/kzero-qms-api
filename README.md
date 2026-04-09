# kzero-qms-api

Backend de IA para o **KzeroSystem** — SaaS multi-tenant de Gestão da Qualidade (SGQ) conforme ISO 9001:2015.

Expõe skills atômicas, pipelines de agentes e workflows legados via HTTP REST. Atua como ponte entre o frontend Next.js ([kzero-system](https://github.com/kzero/kzero-system)) e o kernel AIOS de orquestração de LLMs.

---

## Visão Geral

```
kzero-system (Next.js)
  └── /api/ai/*
        └── HTTP → kzero-qms-api (FastAPI · Railway · porta 8001)
                      ├── skills.py    → OpenAI function calling (outputs estruturados)
                      ├── agents.py    → Pipelines multi-worker com Clone Context
                      └── agent.py     → Workflows legados (OpenAI direto ou AIOS kernel)
                                              └── HTTP → AIOS Kernel (localhost:8000)
```

**Características:**
- Stateless — sem banco de dados ou estado de sessão
- Dual-mode LLM: OpenAI direto (principal) ou AIOS Kernel (fallback)
- Cache in-memory com TTL configurável
- Retry automático (3x, backoff exponencial)
- Sanitização de input (truncamento em 2 000 chars, remoção de control chars)

---

## Endpoints

### Health

| Método | Rota | Descrição |
|--------|------|-----------|
| `GET` | `/health` | `{ "status": "ok", "agent": "kzero_qms" }` |

---

### Skills — Outputs Estruturados (OpenAI Function Calling)

Todos os endpoints de skill aceitam `extra_context` (string) para injeção de Clone Context.

#### Ocorrências

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/skills/occurrences/root-cause` | Análise de causa raiz (Ishikawa 6M) |
| `POST` | `/skills/occurrences/action-plan` | Plano de ação 5W2H |
| `POST` | `/skills/occurrences/classify` | Classificação por tipo, severidade e cláusula ISO |
| `POST` | `/skills/occurrences/report` | Relatório de não-conformidade |

#### Auditorias

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/skills/audits/checklist` | Checklist por cláusulas ISO 9001 |
| `POST` | `/skills/audits/plan` | Plano de auditoria |

#### Documentos

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/skills/documents/draft` | Rascunho estruturado de documento |

#### Riscos

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/skills/risks/suggest` | Identificação de riscos e oportunidades |
| `POST` | `/skills/risks/treatment` | Plano de tratamento 5W2H |

#### Qualidade

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/skills/quality/objectives` | Objetivos da qualidade |
| `POST` | `/skills/quality/swot` | Matriz SWOT |

#### Treinamentos

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/skills/trainings/content` | Conteúdo programático de treinamento |

---

### Agentes — Pipelines Multi-Worker com Clone Context

Agentes sequenciam múltiplas skills em um único pipeline enriquecido com contexto da empresa.

#### `POST /agents/ocorrencias`

Pipeline de 3 etapas para análise completa de ocorrências:

1. **Classificação** — tipo, severidade, cláusula ISO (`suggest_occurrence_classification`)
2. **Causa raiz** — Ishikawa 6M (`suggest_root_cause`)
3. **Plano de ação** — 5W2H, com urgência elevada se houver planos vencidos (`suggest_action_plan`)

```json
{
  "descricao": "Produto entregue com medidas fora de especificação",
  "tipo": "nao_conformidade",
  "departamento": "Produção",
  "occurrence_id": "uuid-opcional",
  "clone_context": { ... }
}
```

**Retorna:** `OcorrenciasAgentResult` — classificação + causas raiz + plano de ação + tokens usados.

#### `POST /agents/documentos`

Pipeline de 1 etapa para rascunho contextualizado de documento:

1. **Rascunho** — seções, código do documento, periodicidade de revisão (`suggest_document_draft`), enriquecido com política, escopo e segmento da empresa.

```json
{
  "titulo": "Procedimento de Controle de Produto Não Conforme",
  "tipo": "procedimento",
  "departamento": "Qualidade",
  "document_id": "uuid-opcional",
  "clone_context": { ... }
}
```

**Retorna:** `DocumentosAgentResult` — rascunho estruturado + tokens usados.

---

### Workflows Legados

Endpoints com respostas em texto livre. Mantidos para compatibilidade.

| Método | Rota | Descrição |
|--------|------|-----------|
| `POST` | `/run` | Roteamento automático por prefixo de comando |
| `POST` | `/incident` | Análise de incidente / NC |
| `POST` | `/audit` | Plano de auditoria |
| `POST` | `/risks` | Avaliação de riscos |
| `POST` | `/document` | Controle de documento |
| `POST` | `/supplier` | Avaliação de fornecedor |
| `POST` | `/fmea` | Análise FMEA |

**Roteamento `/run` por prefixo:**

| Prefixo | Workflow acionado |
|---------|------------------|
| `analise a ocorrencia:` / `ocorrencia:` | `analyze_incident` |
| `auditoria:` / `checklist:` | `generate_audit_plan` |
| `risco:` / `riscos:` | `assess_risks` |
| `documento:` | `control_document` |
| `fornecedor:` / `fornecedores:` | `evaluate_supplier` |
| `fmea:` | `analyze_fmea` |
| *(qualquer outro texto)* | Análise geral ISO 9001 |

---

## Clone Context

O **Clone Context** é a memória operacional da empresa injetada nos prompts para personalizar as respostas de IA.

```python
# Estrutura
class CloneContext:
    empresa: {
        nome: str,
        segmento: str,
        politica_qualidade: str,
        escopo_sgq: str,
    }
    operacional: {
        ncs_abertas: int,
        docs_aguardando_aprovacao: int,
        planos_vencidos: int,
        auditorias_pendentes: int,
    }
    memoria: dict  # Histórico acumulado por saveCloneMemory()
```

**Exemplo de texto injetado no prompt:**

```
Empresa: Metalúrgica Exemplo Ltda
Segmento: Manufatura
Política da Qualidade: Comprometimento com excelência e melhoria contínua.
Escopo do SGQ: Fabricação de componentes metálicos estampados.
Situação atual: 3 NC(s) em aberto, 1 doc(s) aguardando aprovação, 2 plano(s) de ação vencido(s)
```

O Clone Context é montado e enviado pelo `kzero-system` via `getCloneContext()` + `formatCloneContext()` em `lib/ai/clone-context.ts`.

---

## Configuração

### Variáveis de Ambiente

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `OPENAI_API_KEY` | — | **Obrigatório para skills.** LLM principal. |
| `OPENAI_MODEL` | `gpt-4o-mini` | Modelo OpenAI |
| `AIOS_KERNEL_URL` | `http://localhost:8000` | Fallback LLM (workflows legados) |
| `LLM_NAME` | `gpt-4o-mini` | Nome do modelo no AIOS Kernel |
| `LLM_CACHE_TTL` | `3600` | TTL do cache de respostas (segundos) |
| `KZERO_QMS_PORT` | `8001` | Porta do servidor (execução local) |

**Prioridade LLM:** `OPENAI_API_KEY` → `AIOS_KERNEL_URL`

### Arquivo `.env`

```bash
cp .env.example .env
# Preencher OPENAI_API_KEY no mínimo
```

---

## Instalação e Execução

### Desenvolvimento local

```bash
# Instalar dependências
pip install -r requirements.txt

# Rodar com hot-reload
OPENAI_API_KEY=sk-... uvicorn api:app --port 8001 --reload
```

### Docker

```bash
docker build -t kzero-qms-api .
docker run -p 8001:8001 -e OPENAI_API_KEY=sk-... kzero-qms-api
```

### Produção (Railway)

Deploy automático via `railway.toml`. Requer a variável `OPENAI_API_KEY` configurada nas variáveis de ambiente do serviço Railway.

```toml
[build]
builder = "dockerfile"

[deploy]
startCommand = "uvicorn api:app --host 0.0.0.0 --port $PORT"
```

---

## Testes

```bash
# Todos os testes
pytest tests/

# Por módulo
pytest tests/test_skills.py    # Skills com function calling
pytest tests/test_agents.py    # Agentes clone-aware
pytest tests/test_api.py       # Endpoints FastAPI
pytest tests/test_agent.py     # Workflows legados
```

---

## Estrutura do Projeto

```
kzero-qms-api/
├── api.py           # FastAPI router + modelos de request/response
├── agents.py        # Agentes multi-worker com Clone Context (Phase 2)
├── skills.py        # 12 skills atômicas com OpenAI function calling
├── agent.py         # 7 workflows legados + query_llm() dual-mode
├── requirements.txt # Dependências Python
├── Dockerfile       # Imagem para Railway
├── railway.toml     # Configuração CI/CD Railway
├── .env.example     # Template de variáveis de ambiente
└── tests/
    ├── test_api.py
    ├── test_agent.py
    ├── test_agents.py
    └── test_skills.py
```

---

## Integração com kzero-system

O `kzero-system` consome esta API via `lib/ai/aios-client.ts`:

```typescript
// Skill direta
const result = await kzeroQmsSkillRootCause({ description, tipo, departamento, extra_context })

// Pipeline completo de ocorrência (3 workers)
const result = await kzeroQmsAgentOcorrencias({ descricao, tipo, departamento, clone_context })

// Rascunho de documento contextualizado
const result = await kzeroQmsAgentDocumentos({ titulo, tipo, departamento, clone_context })
```

Variável necessária no `kzero-system`:

```
KZERO_QMS_URL=https://kzero-qms-api.up.railway.app   # produção
KZERO_QMS_URL=http://localhost:8001                    # desenvolvimento
```

Todas as rotas `/api/ai/*` do `kzero-system` têm fallback automático para Claude/OpenAI caso a API esteja indisponível.

---

## Dependências Principais

| Pacote | Versão | Uso |
|--------|--------|-----|
| `fastapi` | 0.115.0 | Framework web |
| `uvicorn` | 0.30.6 | Servidor ASGI |
| `pydantic` | 2.7.0 | Validação e serialização |
| `openai` | 1.51.0 | SDK OpenAI (function calling) |
| `requests` | 2.32.3 | HTTP client com retry |
| `cachetools` | 5.3.3 | Cache TTL in-memory |

---

## Licença

Proprietário — KzeroSystem © 2025
