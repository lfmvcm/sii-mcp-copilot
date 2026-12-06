"""API REST en FastAPI con especificación OpenAPI/Swagger."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from sii_mcp_copilot import __version__
from sii_mcp_copilot.analyzer import analyze_normative_impact
from sii_mcp_copilot.config import Settings, get_settings
from sii_mcp_copilot.models import (
    DteValidationRequest,
    DteValidationResponse,
    ImpactAnalysisRequest,
    ImpactAnalysisResponse,
    IngestResponse,
    LceCheckResponse,
    Resolution,
    ResolutionSearchResponse,
)
from sii_mcp_copilot.repository import SiiRepository
from sii_mcp_copilot.validators import validar_dte_xml


class RevResolIngestRequest(BaseModel):
    data_dir: str = Field(..., description="Ruta local a la carpeta data/ generada por RevResol")


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    repo = SiiRepository(cfg.sii_db_path, auto_seed=True)
    if cfg.revresol_data_dir and cfg.revresol_data_dir.exists():
        repo.ingest_revresol_directory(cfg.revresol_data_dir)

    app = FastAPI(
        title="SII-MCP Copilot API",
        version=__version__,
        description=(
            "API REST y capa de servicios de SII-MCP Copilot: búsqueda full-text (SQLite FTS5) "
            "de resoluciones del SII de Chile, verificación de nómina LCE, validación de esquemas "
            "y cuadratura DTE XML, y análisis estructurado de impacto normativo para ERPs."
        ),
    )

    app.state.settings = cfg
    app.state.repo = repo

    @app.get("/health", tags=["Sistema"])
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "resoluciones_indexadas": repo.count_resolutions(),
            "empresas_lce_indexadas": repo.count_lce_companies(),
            "llm_provider": cfg.llm_provider,
        }

    @app.get(
        "/api/v1/resoluciones/search",
        response_model=ResolutionSearchResponse,
        tags=["Resoluciones SII"],
    )
    def search_resoluciones(
        q: str = Query(..., min_length=2, description="Términos a buscar (ej: 'guia despacho', 'IVA', 'LCE')"),
        anio_desde: int | None = Query(default=None, ge=2006, le=2030),
        anio_hasta: int | None = Query(default=None, ge=2006, le=2030),
        limit: int = Query(default=10, ge=1, le=50),
    ) -> ResolutionSearchResponse:
        hits = repo.search_resolutions(q, anio_desde=anio_desde, anio_hasta=anio_hasta, limit=limit)
        return ResolutionSearchResponse(query=q, total=len(hits), results=hits)

    @app.get(
        "/api/v1/resoluciones/{numero}",
        response_model=Resolution,
        tags=["Resoluciones SII"],
    )
    def get_resolucion(
        numero: int,
        anio: int | None = Query(default=None, ge=2006, le=2030),
    ) -> Resolution:
        found = repo.get_resolution(numero=numero, anio=anio)
        if not found:
            raise HTTPException(
                status_code=404,
                detail=f"Resolución N° {numero} no encontrada en el índice.",
            )
        return found

    @app.get(
        "/api/v1/lce/check",
        response_model=LceCheckResponse,
        tags=["LCE"],
    )
    def check_lce(
        q: str = Query(..., min_length=2, description="RUT (con o sin puntos/guión) o razón social"),
        anio: int | None = Query(default=None, ge=2006, le=2030),
    ) -> LceCheckResponse:
        return repo.check_lce(q, anio=anio)

    @app.post(
        "/api/v1/dte/validate",
        response_model=DteValidationResponse,
        tags=["Validación DTE"],
    )
    def validate_dte(payload: DteValidationRequest) -> DteValidationResponse:
        return validar_dte_xml(payload.xml_content)

    @app.post(
        "/api/v1/analyze-impact",
        response_model=ImpactAnalysisResponse,
        tags=["Análisis IA"],
    )
    def analyze_impact(payload: ImpactAnalysisRequest) -> ImpactAnalysisResponse:
        return analyze_normative_impact(repo=repo, settings=cfg, request=payload)

    @app.post(
        "/api/v1/ingest/revresol",
        response_model=IngestResponse,
        tags=["Ingesta"],
    )
    def ingest_revresol(payload: RevResolIngestRequest) -> IngestResponse:
        target = Path(payload.data_dir)
        if not target.exists() or not target.is_dir():
            raise HTTPException(status_code=400, detail="El directorio indicado no existe.")
        return repo.ingest_revresol_directory(target)

    return app


app = create_app()


def run_api() -> None:
    cfg = get_settings()
    uvicorn.run(
        "sii_mcp_copilot.api:app",
        host=cfg.api_host,
        port=cfg.api_port,
        reload=False,
    )


if __name__ == "__main__":
    run_api()
