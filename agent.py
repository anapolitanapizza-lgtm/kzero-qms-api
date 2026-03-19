"""
KzeroQMSAgent - Quality Management System Agent for AIOS
Handles complex multi-step QMS workflows: incident analysis,
corrective actions, audit preparation, risk assessment,
document control, supplier evaluation, and FMEA.

Usage:
  cd C:/Users/paulo/AIOS
  PYTHONPATH=. PYTHONIOENCODING=utf-8 ./venv/Scripts/python agents/kzero_qms/agent.py \
    --task "Analise a ocorrencia: Produto entregue com defeito no departamento de expedicao"
  --task "documento: Procedimento de controle de calibracao"
  --task "fornecedor: Fornecedor de materia-prima para industria alimenticia"
  --task "fmea: Processo de solda em linha de montagem"

Or via run-agent CLI:
  ./venv/Scripts/run-agent --agent_path agents/kzero_qms \
    --task_input "Analise a ocorrencia: ..."

Environment variables:
  AIOS_KERNEL_URL  - Kernel address (default: http://localhost:8000)
  LLM_NAME         - Model name (default: llama3.2:3b)
  LLM_CACHE_TTL    - Cache TTL in seconds (default: 3600)
"""

import argparse
import json
import logging
import os
import re
from typing import Optional

import requests
from cachetools import TTLCache, cached
from cachetools.keys import hashkey
from pydantic import BaseModel
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("kzero_qms")

AIOS_KERNEL_URL = os.getenv("AIOS_KERNEL_URL", "")
LLM_NAME = os.getenv("LLM_NAME", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MAX_INPUT_LENGTH = 2000
LLM_CACHE_TTL = int(os.getenv("LLM_CACHE_TTL", "3600"))  # seconds
_llm_cache: TTLCache = TTLCache(maxsize=128, ttl=LLM_CACHE_TTL)

_session = requests.Session()
_retry = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
_session.mount("http://", HTTPAdapter(max_retries=_retry))
_session.mount("https://", HTTPAdapter(max_retries=_retry))


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------

class IncidentResult(BaseModel):
    task: str = "incident_analysis"
    input: str
    root_cause_analysis: Optional[str] = None
    corrective_actions: Optional[str] = None
    risk_assessment: Optional[str] = None
    error: Optional[str] = None


class AuditResult(BaseModel):
    task: str = "audit_plan"
    input: str
    checklist: Optional[str] = None
    schedule: Optional[str] = None
    error: Optional[str] = None


class RiskResult(BaseModel):
    task: str = "risk_assessment"
    input: str
    risks: Optional[str] = None
    opportunities: Optional[str] = None
    error: Optional[str] = None


class GeneralResult(BaseModel):
    task: str = "general_analysis"
    input: str
    result: Optional[str] = None
    error: Optional[str] = None


class DocumentResult(BaseModel):
    task: str = "document_control"
    input: str
    document_structure: Optional[str] = None
    review_workflow: Optional[str] = None
    distribution_control: Optional[str] = None
    error: Optional[str] = None


class SupplierResult(BaseModel):
    task: str = "supplier_evaluation"
    input: str
    qualification: Optional[str] = None
    scoring: Optional[str] = None
    development_plan: Optional[str] = None
    error: Optional[str] = None


class FMEAResult(BaseModel):
    task: str = "fmea"
    input: str
    failure_modes: Optional[str] = None
    rpn_analysis: Optional[str] = None
    action_plan: Optional[str] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(text: str) -> str:
    """Remove control characters and enforce max length."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return text[:MAX_INPUT_LENGTH]


@cached(_llm_cache, key=lambda prompt, agent_name="kzero_qms": hashkey(prompt, agent_name))
def query_llm(prompt: str, agent_name: str = "kzero_qms") -> str:
    """Send a prompt to the LLM. Uses OpenAI directly if OPENAI_API_KEY is set,
    otherwise falls back to the AIOS kernel (requires AIOS_KERNEL_URL)."""
    # --- OpenAI direct ---
    if OPENAI_API_KEY:
        import openai  # lazy import — not required if using AIOS kernel
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        completion = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1200,
        )
        message = completion.choices[0].message.content
        if not message:
            raise ValueError("OpenAI retornou resposta vazia")
        return message

    # --- AIOS kernel fallback ---
    if not AIOS_KERNEL_URL:
        raise ValueError("Configure OPENAI_API_KEY ou AIOS_KERNEL_URL")
    payload = {
        "agent_name": agent_name,
        "query_type": "llm",
        "query_data": {
            "messages": [{"role": "user", "content": prompt}],
            "llm_name": LLM_NAME,
        },
    }
    response = _session.post(f"{AIOS_KERNEL_URL}/query", json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    message = data.get("response", {}).get("response_message")
    if message is None:
        raise ValueError(f"Resposta inesperada do kernel: {data}")
    return message


# ---------------------------------------------------------------------------
# Workflows
# ---------------------------------------------------------------------------

def analyze_incident(description: str) -> IncidentResult:
    """Multi-step incident analysis: root cause + corrective actions + risk assessment."""
    description = _sanitize(description)
    logger.info("Iniciando analise de ocorrencia...")

    try:
        logger.info("Passo 1/3: Analise de causa raiz (Ishikawa)...")
        root_cause = query_llm(
            f"""Voce e um especialista em Gestao da Qualidade (ISO 9001:2015).

Analise a seguinte ocorrencia e identifique as possiveis causas raiz usando o metodo Ishikawa (6M):

Ocorrencia: {description}

Responda com:
1. Causa raiz mais provavel
2. Categoria (Maquina/Metodo/Mao de Obra/Material/Meio Ambiente/Medicao)
3. Justificativa (max 2 frases)

Seja direto e objetivo."""
        )

        logger.info("Passo 2/3: Gerando plano de acao corretiva (5W2H)...")
        corrective_actions = query_llm(
            f"""Voce e um especialista em planos de acao corretiva ISO 9001:2015.

Ocorrencia: {description}
Causa raiz identificada: {root_cause}

Gere 3 acoes corretivas no formato 5W2H (O que / Por que / Quem / Quando / Como).
Priorize eliminar a causa raiz, nao apenas os sintomas.
Seja pratico e direto."""
        )

        logger.info("Passo 3/3: Avaliando risco de reincidencia...")
        risk_assessment = query_llm(
            f"""Voce e especialista em gestao de riscos ISO 9001:2015.

Ocorrencia: {description}
Causa raiz: {root_cause}

Avalie:
1. Probabilidade de reincidencia (Baixa/Media/Alta) com justificativa
2. Impacto potencial (Baixo/Medio/Alto)
3. Uma medida preventiva adicional para evitar reincidencia

Resposta curta e objetiva."""
        )

    except (requests.RequestException, ValueError) as e:
        logger.error("Falha na analise de ocorrencia: %s", e)
        return IncidentResult(input=description, error=str(e))

    return IncidentResult(
        input=description,
        root_cause_analysis=root_cause,
        corrective_actions=corrective_actions,
        risk_assessment=risk_assessment,
    )


def generate_audit_plan(scope: str) -> AuditResult:
    """Generate a complete audit plan with checklist and schedule."""
    scope = _sanitize(scope)
    logger.info("Gerando plano de auditoria...")

    try:
        logger.info("Passo 1/2: Gerando checklist de auditoria...")
        checklist = query_llm(
            f"""Voce e especialista em auditorias ISO 9001:2015.

Escopo da auditoria: {scope}

Gere 8 itens de checklist para auditoria interna, cada um com:
- Clausula ISO 9001:2015 referenciada
- Pergunta objetiva e verificavel
- Evidencia esperada

Seja especifico e pratico."""
        )

        logger.info("Passo 2/2: Sugerindo cronograma...")
        schedule = query_llm(
            f"""Voce e um auditor lider certificado ISO 9001.

Para uma auditoria interna com escopo: {scope}

Sugira:
1. Duracao total recomendada
2. Sequencia de areas/processos a auditar
3. Recursos necessarios (auditores, documentos)
4. 3 pontos de atencao especiais para este escopo

Resposta pratica e direta."""
        )

    except (requests.RequestException, ValueError) as e:
        logger.error("Falha na geracao do plano de auditoria: %s", e)
        return AuditResult(input=scope, error=str(e))

    return AuditResult(input=scope, checklist=checklist, schedule=schedule)


def assess_risks(context: str) -> RiskResult:
    """Comprehensive risk and opportunity assessment."""
    context = _sanitize(context)
    logger.info("Realizando avaliacao de riscos e oportunidades...")

    try:
        logger.info("Passo 1/2: Identificando riscos...")
        risks = query_llm(
            f"""Voce e especialista em gestao de riscos ISO 9001:2015 clausula 6.1.

Contexto organizacional: {context}

Identifique 4 riscos criticos para este contexto:
- Titulo do risco
- Categoria (Qualidade/Operacional/Regulatorio/Financeiro/Ambiental)
- Probabilidade (1-5) e Impacto (1-5)
- Acao de tratamento recomendada

Seja especifico para o contexto fornecido."""
        )

        logger.info("Passo 2/2: Identificando oportunidades...")
        opportunities = query_llm(
            f"""Voce e especialista em melhoria continua ISO 9001:2015.

Contexto: {context}

Identifique 3 oportunidades de melhoria relevantes:
- Titulo da oportunidade
- Beneficio esperado
- Como implementar (passos praticos)

Foco em oportunidades reais e implementaveis."""
        )

    except (requests.RequestException, ValueError) as e:
        logger.error("Falha na avaliacao de riscos: %s", e)
        return RiskResult(input=context, error=str(e))

    return RiskResult(input=context, risks=risks, opportunities=opportunities)


def control_document(description: str) -> DocumentResult:
    """Document control: structure + review/approval workflow + distribution control."""
    description = _sanitize(description)
    logger.info("Iniciando controle de documento...")

    try:
        logger.info("Passo 1/3: Definindo estrutura do documento...")
        document_structure = query_llm(
            f"""Voce e especialista em controle de documentos ISO 9001:2015 clausula 7.5.

Documento: {description}

Defina a estrutura completa do documento com:
1. Cabecalho obrigatorio (codigo, revisao, data, aprovacao)
2. Secoes recomendadas com descricao de cada uma
3. Nivel de confidencialidade sugerido
4. Formato e meio de armazenamento recomendado

Seja especifico e alinhado com ISO 9001:2015."""
        )

        logger.info("Passo 2/3: Definindo fluxo de revisao e aprovacao...")
        review_workflow = query_llm(
            f"""Voce e especialista em gestao de documentos ISO 9001:2015.

Documento: {description}
Estrutura definida: {document_structure}

Defina o fluxo de revisao e aprovacao com:
1. Responsavel pela elaboracao
2. Responsavel pela revisao tecnica
3. Responsavel pela aprovacao final
4. Criterios para revisao periodica (frequencia e gatilhos)
5. Controle de versoes (como gerenciar obsoletos)

Resposta pratica e direta."""
        )

        logger.info("Passo 3/3: Planejando distribuicao e controle...")
        distribution_control = query_llm(
            f"""Voce e especialista em controle de distribuicao de documentos ISO 9001:2015.

Documento: {description}

Defina o plano de distribuicao e controle:
1. Lista de destinatarios e seus papeis
2. Metodo de distribuicao (fisico/digital)
3. Controle de copias controladas vs nao controladas
4. Procedimento para recolhimento de versoes obsoletas
5. Registro de distribuicao necessario

Seja objetivo e pratico."""
        )

    except (requests.RequestException, ValueError) as e:
        logger.error("Falha no controle de documento: %s", e)
        return DocumentResult(input=description, error=str(e))

    return DocumentResult(
        input=description,
        document_structure=document_structure,
        review_workflow=review_workflow,
        distribution_control=distribution_control,
    )


def evaluate_supplier(description: str) -> SupplierResult:
    """Supplier evaluation: qualification + scoring + development plan."""
    description = _sanitize(description)
    logger.info("Iniciando avaliacao de fornecedor...")

    try:
        logger.info("Passo 1/3: Definindo criterios de qualificacao...")
        qualification = query_llm(
            f"""Voce e especialista em gestao de fornecedores ISO 9001:2015 clausula 8.4.

Fornecedor/contexto: {description}

Defina os criterios de qualificacao inicial com:
1. Documentos obrigatorios a solicitar (certificacoes, licencas, etc.)
2. Criterios tecnicos minimos a avaliar
3. Criterios de capacidade produtiva
4. Criterios de conformidade legal e regulatoria
5. Metodo de avaliacao inicial recomendado (visita, questionario, auditoria)

Seja especifico para o tipo de fornecedor descrito."""
        )

        logger.info("Passo 2/3: Gerando matriz de pontuacao...")
        scoring = query_llm(
            f"""Voce e especialista em avaliacao de desempenho de fornecedores ISO 9001:2015.

Fornecedor/contexto: {description}
Criterios de qualificacao: {qualification}

Crie uma matriz de pontuacao com:
1. 5 indicadores de desempenho com peso percentual (total 100%)
2. Escala de pontuacao para cada indicador (1-5 com descricao de cada nivel)
3. Nota minima para aprovacao
4. Classificacao final (Aprovado/Aprovado Condicional/Reprovado)

Formato tabular e objetivo."""
        )

        logger.info("Passo 3/3: Elaborando plano de desenvolvimento...")
        development_plan = query_llm(
            f"""Voce e especialista em desenvolvimento de fornecedores ISO 9001:2015.

Fornecedor/contexto: {description}

Elabore um plano de desenvolvimento com:
1. Acoes de melhoria prioritarias (minimo 3)
2. Metas mensuraveis para cada acao
3. Prazo e responsavel por acompanhamento
4. Indicadores de monitoramento continuo
5. Criterios para reavaliacao e possivel descredenciamento

Foco em acoes praticas e implementaveis."""
        )

    except (requests.RequestException, ValueError) as e:
        logger.error("Falha na avaliacao de fornecedor: %s", e)
        return SupplierResult(input=description, error=str(e))

    return SupplierResult(
        input=description,
        qualification=qualification,
        scoring=scoring,
        development_plan=development_plan,
    )


def analyze_fmea(process: str) -> FMEAResult:
    """FMEA analysis: failure modes + RPN scoring + action plan."""
    process = _sanitize(process)
    logger.info("Iniciando analise FMEA...")

    try:
        logger.info("Passo 1/3: Identificando modos de falha...")
        failure_modes = query_llm(
            f"""Voce e especialista em FMEA (Failure Mode and Effects Analysis).

Processo/produto: {process}

Identifique os 5 principais modos de falha potenciais com:
1. Modo de falha (o que pode falhar)
2. Efeito da falha (impacto no cliente/processo)
3. Causa potencial da falha
4. Controles de prevencao atuais
5. Controles de deteccao atuais

Seja especifico para o processo descrito."""
        )

        logger.info("Passo 2/3: Calculando RPN (Severidade x Ocorrencia x Deteccao)...")
        rpn_analysis = query_llm(
            f"""Voce e especialista em FMEA com foco em calculo de RPN.

Processo/produto: {process}
Modos de falha identificados: {failure_modes}

Para cada modo de falha, atribua:
1. Severidade (S): 1-10 com justificativa
2. Ocorrencia (O): 1-10 com justificativa
3. Deteccao (D): 1-10 com justificativa
4. RPN = S x O x D
5. Classificacao de risco: Critico (RPN>200) / Alto (100-200) / Medio (50-99) / Baixo (<50)

Apresente em formato de tabela clara."""
        )

        logger.info("Passo 3/3: Gerando plano de acao para RPN criticos...")
        action_plan = query_llm(
            f"""Voce e especialista em reducao de RPN e melhoria de processos.

Processo/produto: {process}
Analise de RPN: {rpn_analysis}

Para os modos de falha com RPN mais alto, defina:
1. Acao recomendada (prevencao ou deteccao)
2. Responsavel pela implementacao
3. Prazo estimado
4. RPN alvo apos implementacao da acao
5. Metodo de verificacao da eficacia

Priorize acoes de maior impacto na reducao do risco."""
        )

    except (requests.RequestException, ValueError) as e:
        logger.error("Falha na analise FMEA: %s", e)
        return FMEAResult(input=process, error=str(e))

    return FMEAResult(
        input=process,
        failure_modes=failure_modes,
        rpn_analysis=rpn_analysis,
        action_plan=action_plan,
    )


def run(task_input: str) -> dict:
    """Main agent entry point. Routes to the appropriate workflow."""
    task_lower = task_input.lower()

    if re.match(r"^(analise a ocorrencia|ocorrencia:)", task_lower):
        return analyze_incident(task_input).model_dump(exclude_none=True)
    elif re.match(r"^(auditoria:|checklist:)", task_lower):
        return generate_audit_plan(task_input).model_dump(exclude_none=True)
    elif re.match(r"^riscos?:", task_lower):
        return assess_risks(task_input).model_dump(exclude_none=True)
    elif re.match(r"^documento:", task_lower):
        return control_document(task_input).model_dump(exclude_none=True)
    elif re.match(r"^fornecedor(es)?:", task_lower):
        return evaluate_supplier(task_input).model_dump(exclude_none=True)
    elif re.match(r"^fmea:", task_lower):
        return analyze_fmea(task_input).model_dump(exclude_none=True)
    else:
        logger.info("Realizando analise geral de qualidade...")
        try:
            content = query_llm(
                f"""Voce e um consultor especialista em ISO 9001:2015 e Gestao da Qualidade.

Tarefa: {_sanitize(task_input)}

Responda de forma estruturada com recomendacoes praticas baseadas na ISO 9001:2015.
Seja objetivo e direto ao ponto."""
            )
        except (requests.RequestException, ValueError) as e:
            logger.error("Falha na analise geral: %s", e)
            return GeneralResult(input=task_input, error=str(e)).model_dump(exclude_none=True)
        return GeneralResult(input=task_input, result=content).model_dump(exclude_none=True)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="KzeroQMS AIOS Agent")
    parser.add_argument("--task", "--task_input", dest="task_input", required=True, help="Task description")
    parser.add_argument("--output", choices=["text", "json"], default="text", help="Output format")
    args = parser.parse_args()

    result = run(args.task_input)

    print("\n" + "=" * 60)
    print("[QMS Agent] Analise concluida!")
    print("=" * 60 + "\n")

    if args.output == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if "error" in result:
            print(f"[ERRO] Nao foi possivel concluir a analise: {result['error']}")
        else:
            for key, value in result.items():
                if key not in ("task", "input"):
                    print(f"\n### {key.upper().replace('_', ' ')} ###\n")
                    print(value)


if __name__ == "__main__":
    main()
