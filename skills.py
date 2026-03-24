"""
KzeroQMS Skills — Structured AI outputs using function calling.

Differs from agent.py workflows (plain text) by returning typed JSON
that the frontend can directly render without parsing.
"""

import logging
import os
from typing import List, Optional

import openai
from pydantic import BaseModel

logger = logging.getLogger("kzero_qms.skills")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class RootCauseItem(BaseModel):
    cause: str
    category: Optional[str] = None  # método, máquina, material, mão de obra, meio ambiente, medição
    confidence: Optional[float] = None


class RootCauseSuggestionResponse(BaseModel):
    occurrence_id: Optional[str] = None
    root_causes: List[RootCauseItem]
    reasoning: str
    provider: str = "kzero-qms-api"
    model: Optional[str] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Function calling schema
# ---------------------------------------------------------------------------

ROOT_CAUSE_TOOL = {
    "type": "function",
    "function": {
        "name": "set_root_cause_analysis",
        "description": "Estruturar causas raiz para uma ocorrência de qualidade ISO 9001:2015.",
        "parameters": {
            "type": "object",
            "properties": {
                "root_causes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "cause": {"type": "string", "description": "Descrição objetiva da causa raiz"},
                            "category": {
                                "type": "string",
                                "description": "Categoria Ishikawa 6M",
                                "enum": ["método", "máquina", "material", "mão de obra", "meio ambiente", "medição"],
                            },
                            "confidence": {
                                "type": "number",
                                "description": "Confiança na causa (0.0 a 1.0)",
                                "minimum": 0,
                                "maximum": 1,
                            },
                        },
                        "required": ["cause", "category"],
                    },
                    "minItems": 1,
                    "maxItems": 5,
                },
                "reasoning": {
                    "type": "string",
                    "description": "Explicação em linguagem natural da análise de causa raiz (2-4 frases).",
                },
            },
            "required": ["root_causes", "reasoning"],
        },
    },
}


# ---------------------------------------------------------------------------
# Skill: root cause suggestion
# ---------------------------------------------------------------------------

def suggest_root_cause(
    description: str,
    tipo: Optional[str] = None,
    departamento: Optional[str] = None,
    occurrence_id: Optional[str] = None,
    language: str = "pt-BR",
) -> RootCauseSuggestionResponse:
    """
    Structured root cause analysis using Ishikawa 6M via function calling.
    Returns typed RootCauseItem list instead of plain text.
    """
    if not OPENAI_API_KEY:
        return RootCauseSuggestionResponse(
            occurrence_id=occurrence_id,
            root_causes=[],
            reasoning="",
            error="OPENAI_API_KEY não configurada. Configure a variável de ambiente.",
        )

    context_parts = [f"Descrição: {description}"]
    if tipo:
        context_parts.append(f"Tipo: {tipo}")
    if departamento:
        context_parts.append(f"Departamento: {departamento}")

    prompt = f"""Você é um especialista em Gestão da Qualidade ISO 9001:2015 com expertise em análise de causa raiz pelo método Ishikawa (6M).

Analise a seguinte ocorrência e identifique as causas raiz mais prováveis:

{chr(10).join(context_parts)}

Use o método Ishikawa para categorizar cada causa nas 6 categorias (Método, Máquina, Material, Mão de Obra, Meio Ambiente, Medição).
Priorize causas raiz reais, não sintomas.
Idioma da resposta: {language}"""

    try:
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            tools=[ROOT_CAUSE_TOOL],
            tool_choice={"type": "function", "function": {"name": "set_root_cause_analysis"}},
            max_tokens=1000,
        )

        usage = response.usage
        message = response.choices[0].message

        if not message.tool_calls:
            return RootCauseSuggestionResponse(
                occurrence_id=occurrence_id,
                root_causes=[],
                reasoning="",
                error="Modelo não retornou análise estruturada.",
            )

        import json
        args = json.loads(message.tool_calls[0].function.arguments)

        root_causes = [
            RootCauseItem(
                cause=item["cause"],
                category=item.get("category"),
                confidence=item.get("confidence"),
            )
            for item in args.get("root_causes", [])
        ]

        return RootCauseSuggestionResponse(
            occurrence_id=occurrence_id,
            root_causes=root_causes,
            reasoning=args.get("reasoning", ""),
            provider="kzero-qms-api",
            model=OPENAI_MODEL,
            prompt_tokens=usage.prompt_tokens if usage else None,
            completion_tokens=usage.completion_tokens if usage else None,
            total_tokens=usage.total_tokens if usage else None,
        )

    except Exception as e:
        logger.error("Falha em suggest_root_cause: %s", e)
        return RootCauseSuggestionResponse(
            occurrence_id=occurrence_id,
            root_causes=[],
            reasoning="",
            error=str(e),
        )
