"""
KzeroQMS HTTP API Server
Exposes kzero_qms workflows via FastAPI so kzero-system can call them directly.

Usage:
  cd C:/Users/paulo/AIOS
  PYTHONPATH=. ./venv/Scripts/python agents/kzero_qms/api.py
  # or
  PYTHONPATH=. ./venv/Scripts/uvicorn agents.kzero_qms.api:app --port 8001 --reload

Endpoints:
  POST /run          - Run any workflow via command routing (same as CLI)
  POST /incident     - Incident analysis (Ishikawa + corrective actions)
  POST /audit        - Audit checklist generation
  POST /risks        - Risk & opportunity assessment
  POST /document     - Document control structure
  POST /supplier     - Supplier evaluation
  POST /fmea         - FMEA analysis
  GET  /health       - Health check

Skills (structured function-calling outputs):
  POST /skills/occurrences/root-cause  - Root cause analysis (RootCauseItem[])
"""

import logging
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import (
    analyze_fmea,
    analyze_incident,
    assess_risks,
    control_document,
    evaluate_supplier,
    generate_audit_plan,
    run,
)
from skills import suggest_root_cause

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("kzero_qms.api")

app = FastAPI(
    title="KzeroQMS API",
    description="Quality Management System workflows powered by kzero_qms agent",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request/Response models
# ---------------------------------------------------------------------------

class RunRequest(BaseModel):
    task: str  # Free-form command, e.g. "analise a ocorrencia: produto com defeito"


class IncidentRequest(BaseModel):
    description: str
    tipo: Optional[str] = None        # nc | melhoria | observacao
    departamento: Optional[str] = None
    origem: Optional[str] = None


class AuditRequest(BaseModel):
    scope: str
    title: Optional[str] = None


class RisksRequest(BaseModel):
    context: str


class DocumentRequest(BaseModel):
    title: str
    tipo: Optional[str] = None


class SupplierRequest(BaseModel):
    description: str


class FMEARequest(BaseModel):
    process: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok", "agent": "kzero_qms"}


@app.post("/run")
def run_command(req: RunRequest):
    """Generic entry point — routes to the appropriate workflow by command prefix."""
    logger.info("POST /run task=%s", req.task[:80])
    try:
        result = run(req.task)
        if result.get("error"):
            raise HTTPException(status_code=500, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error in /run: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/incident")
def incident(req: IncidentRequest):
    """Incident / non-conformance analysis: Ishikawa 6M + corrective actions."""
    parts = []
    if req.tipo:
        parts.append(f"Tipo: {req.tipo}")
    if req.departamento:
        parts.append(f"Departamento: {req.departamento}")
    if req.origem:
        parts.append(f"Origem: {req.origem}")
    parts.append(req.description)
    task = "analise a ocorrencia: " + " | ".join(parts)
    logger.info("POST /incident task=%s", task[:80])
    try:
        result = analyze_incident(task)
        return result.model_dump(exclude_none=True)
    except Exception as e:
        logger.error("Error in /incident: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/audit")
def audit(req: AuditRequest):
    """Generate audit checklist for a given scope/title."""
    task = f"auditoria: {req.title or req.scope}"
    if req.title and req.scope and req.title != req.scope:
        task += f" — {req.scope}"
    logger.info("POST /audit task=%s", task[:80])
    try:
        result = generate_audit_plan(task)
        return result.model_dump(exclude_none=True)
    except Exception as e:
        logger.error("Error in /audit: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/risks")
def risks(req: RisksRequest):
    """Risk and opportunity assessment (ISO 9001:2015 clause 6.1)."""
    task = f"riscos: {req.context}"
    logger.info("POST /risks task=%s", task[:80])
    try:
        result = assess_risks(task)
        return result.model_dump(exclude_none=True)
    except Exception as e:
        logger.error("Error in /risks: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/document")
def document(req: DocumentRequest):
    """Document control structure, review workflow, distribution."""
    task = f"documento: {req.title}"
    if req.tipo:
        task += f" ({req.tipo})"
    logger.info("POST /document task=%s", task[:80])
    try:
        result = control_document(task)
        return result.model_dump(exclude_none=True)
    except Exception as e:
        logger.error("Error in /document: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/supplier")
def supplier(req: SupplierRequest):
    """Supplier qualification, scoring and development plan."""
    task = f"fornecedor: {req.description}"
    logger.info("POST /supplier task=%s", task[:80])
    try:
        result = evaluate_supplier(task)
        return result.model_dump(exclude_none=True)
    except Exception as e:
        logger.error("Error in /supplier: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/fmea")
def fmea(req: FMEARequest):
    """FMEA analysis: failure modes, RPN and action plan."""
    task = f"fmea: {req.process}"
    logger.info("POST /fmea task=%s", task[:80])
    try:
        result = analyze_fmea(task)
        return result.model_dump(exclude_none=True)
    except Exception as e:
        logger.error("Error in /fmea: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Skills routes (structured function-calling outputs)
# ---------------------------------------------------------------------------

class RootCauseSkillRequest(BaseModel):
    description: str
    tipo: Optional[str] = None
    departamento: Optional[str] = None
    occurrence_id: Optional[str] = None
    language: str = "pt-BR"


@app.post("/skills/occurrences/root-cause")
def skills_root_cause(req: RootCauseSkillRequest):
    """Structured root cause analysis (Ishikawa 6M) via function calling.
    Returns typed RootCauseItem[] instead of plain text."""
    logger.info("POST /skills/occurrences/root-cause occurrence_id=%s", req.occurrence_id)
    try:
        result = suggest_root_cause(
            description=req.description,
            tipo=req.tipo,
            departamento=req.departamento,
            occurrence_id=req.occurrence_id,
            language=req.language,
        )
        if result.error:
            raise HTTPException(status_code=500, detail=result.error)
        return result.model_dump(exclude_none=True)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error in /skills/occurrences/root-cause: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("KZERO_QMS_PORT", "8001"))
    logger.info("Starting KzeroQMS API on port %d", port)
    uvicorn.run("agents.kzero_qms.api:app", host="0.0.0.0", port=port, reload=False)
