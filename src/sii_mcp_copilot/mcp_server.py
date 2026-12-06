"""Servidor oficial Model Context Protocol (MCP) sobre transporte stdio."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from sii_mcp_copilot.analyzer import analyze_normative_impact
from sii_mcp_copilot.config import Settings, get_settings
from sii_mcp_copilot.models import ImpactAnalysisRequest
from sii_mcp_copilot.repository import SiiRepository
from sii_mcp_copilot.validators import validar_dte_xml


def create_mcp_server(
    repo: SiiRepository | None = None,
    settings: Settings | None = None,
) -> MCPServer:
    cfg = settings or get_settings()
    store = repo or SiiRepository(cfg.sii_db_path, auto_seed=True)
    if cfg.revresol_data_dir and cfg.revresol_data_dir.exists():
        store.ingest_revresol_directory(cfg.revresol_data_dir)

    mcp = MCPServer(
        name="sii-mcp-copilot",
        instructions=(
            "Herramientas especializadas en normativa del Servicio de Impuestos Internos (SII) de Chile: "
            "búsqueda FTS5 de resoluciones exentas, validación de XML DTE, verificación de empresas LCE "
            "y análisis de impacto técnico sobre ERPs (SAP Business One, Odoo, QAD)."
        ),
    )

    @mcp.tool()
    def buscar_resoluciones_sii(
        query: str,
        anio_desde: int | None = None,
        anio_hasta: int | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Busca resoluciones exentas del SII usando índice SQLite FTS5 (BM25)."""
        hits = store.search_resolutions(
            query=query,
            anio_desde=anio_desde,
            anio_hasta=anio_hasta,
            limit=max(1, min(limit, 25)),
        )
        return {
            "query": query,
            "total": len(hits),
            "results": [h.model_dump() for h in hits],
        }

    @mcp.tool()
    def obtener_resolucion_sii(numero: int, anio: int | None = None) -> dict[str, Any]:
        """Obtiene la ficha y texto completo de una resolución SII por su número y año opcional."""
        res = store.get_resolution(numero=numero, anio=anio)
        if not res:
            return {"found": False, "error": f"Resolución N° {numero} no encontrada."}
        return {"found": True, "resolution": res.model_dump()}

    @mcp.tool()
    def verificar_empresa_lce(query: str, anio: int | None = None) -> dict[str, Any]:
        """Verifica si una empresa (por RUT o razón social) figura autorizada en nómina LCE y valida RUT módulo 11."""
        return store.check_lce(query=query, anio=anio).model_dump()

    @mcp.tool()
    def validar_dte_xml_sii(xml_content: str) -> dict[str, Any]:
        """Valida estructura XML de un DTE chileno: TipoDTE, Folio, FchEmis, RUTs módulo 11, IVA 19%, totales y TED."""
        return validar_dte_xml(xml_content).model_dump()

    @mcp.tool()
    def analizar_impacto_normativo(
        consulta: str,
        erp_objetivo: str = "SAP Business One",
        anio_desde: int | None = None,
    ) -> dict[str, Any]:
        """Analiza el impacto técnico y funcional de resoluciones SII sobre un ERP con citas verificables."""
        req = ImpactAnalysisRequest(
            consulta=consulta,
            erp_objetivo=erp_objetivo,
            anio_desde=anio_desde,
        )
        return analyze_normative_impact(repo=store, settings=cfg, request=req).model_dump()

    @mcp.resource("sii://indice/estado")
    def estado_indice() -> str:
        """Resumen del estado actual del índice local FTS5 y nómina LCE."""
        return json.dumps(
            {
                "resoluciones_indexadas": store.count_resolutions(),
                "empresas_lce_indexadas": store.count_lce_companies(),
                "llm_provider": cfg.llm_provider,
            },
            ensure_ascii=False,
            indent=2,
        )

    return mcp


def run_stdio() -> None:
    server = create_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    run_stdio()
