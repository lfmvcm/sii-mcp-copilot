"""Tests de integración para FastAPI, SQLite FTS5, importador RevResol y servidor MCP."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient

from sii_mcp_copilot.api import create_app
from sii_mcp_copilot.config import Settings
from sii_mcp_copilot.mcp_server import create_mcp_server
from sii_mcp_copilot.repository import SiiRepository
from tests.test_validators import VALID_DTE_XML


def _build_settings(tmp_path: Path) -> Settings:
    return Settings(
        sii_db_path=tmp_path / "test_copilot.db",
        llm_provider="heuristic",
    )


class TestFastApiEndpoints:
    def test_health_returns_seeded_counts(self, tmp_path: Path) -> None:
        client = TestClient(create_app(_build_settings(tmp_path)))
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["resoluciones_indexadas"] >= 5
        assert body["empresas_lce_indexadas"] >= 4

    def test_search_resoluciones_fts5(self, tmp_path: Path) -> None:
        client = TestClient(create_app(_build_settings(tmp_path)))
        resp = client.get("/api/v1/resoluciones/search", params={"q": "guia despacho"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert any(r["numero"] == 38 for r in data["results"])

    def test_get_resolucion_found_and_not_found(self, tmp_path: Path) -> None:
        client = TestClient(create_app(_build_settings(tmp_path)))
        ok = client.get("/api/v1/resoluciones/64", params={"anio": 2025})
        assert ok.status_code == 200
        assert "LCE" in ok.json()["descripcion"]

        missing = client.get("/api/v1/resoluciones/99999")
        assert missing.status_code == 404

    def test_check_lce_by_rut_and_name(self, tmp_path: Path) -> None:
        client = TestClient(create_app(_build_settings(tmp_path)))
        by_rut = client.get("/api/v1/lce/check", params={"q": "76.123.456-0"})
        assert by_rut.status_code == 200
        body = by_rut.json()
        assert body["rut_valido"] is True
        assert body["autorizada"] is True
        assert body["coincidencias"][0]["razon_social"] == "DEMO INTEGRACIONES ERP SPA"

        by_name = client.get("/api/v1/lce/check", params={"q": "FACTORING"})
        assert by_name.status_code == 200
        assert by_name.json()["autorizada"] is True

    def test_validate_dte_endpoint(self, tmp_path: Path) -> None:
        client = TestClient(create_app(_build_settings(tmp_path)))
        resp = client.post("/api/v1/dte/validate", json={"xml_content": VALID_DTE_XML})
        assert resp.status_code == 200
        assert resp.json()["valido"] is True

    def test_analyze_impact_endpoint(self, tmp_path: Path) -> None:
        client = TestClient(create_app(_build_settings(tmp_path)))
        resp = client.post(
            "/api/v1/analyze-impact",
            json={
                "consulta": "cambios en folios CAF y timbraje TED para DTE",
                "erp_objetivo": "SAP Business One",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["nivel_impacto"] == "alto"
        assert data["erp_objetivo"] == "SAP Business One"
        assert len(data["citas"]) >= 1
        assert len(data["acciones_tecnicas"]) >= 2

    def test_ingest_revresol_format(self, tmp_path: Path) -> None:
        rev_data = tmp_path / "revresol_data"
        (rev_data / "resoluciones").mkdir(parents=True)
        (rev_data / "lce").mkdir(parents=True)

        (rev_data / "resoluciones" / "index_2026.json").write_text(
            json.dumps(
                {
                    "reso77.pdf": {
                        "numero": 77,
                        "fecha": "2026-08-10",
                        "titulo": "Resolución Exenta SII N° 77 del 10 de agosto del 2026",
                        "descripcion": "Pruebas de interoperabilidad REST para Odoo ERP",
                        "fuente": "SUBDIRECCIÓN TI",
                        "url": "https://www.sii.cl/resoluciones/2026/reso77.pdf",
                        "texto": "Instrucciones específicas para conectores REST Odoo y SAP.",
                    }
                }
            ),
            encoding="utf-8",
        )
        (rev_data / "lce" / "lce_todos.json").write_text(
            json.dumps(
                {
                    "2026": [
                        {
                            "n": 1,
                            "rut": "76000000-0",
                            "razon": "EMPRESA IMPORTADA REVRESOL SPA",
                            "nres": "77",
                            "fecha": "10-08-2026",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )

        client = TestClient(create_app(_build_settings(tmp_path)))
        ingest = client.post("/api/v1/ingest/revresol", json={"data_dir": str(rev_data)})
        assert ingest.status_code == 200
        assert ingest.json()["resoluciones_cargadas"] == 1
        assert ingest.json()["empresas_lce_cargadas"] == 1

        search = client.get("/api/v1/resoluciones/search", params={"q": "Odoo"})
        assert any(r["numero"] == 77 for r in search.json()["results"])


class TestMcpServerTools:
    def test_mcp_exposes_five_tools_and_executes_them(self, tmp_path: Path) -> None:
        settings = _build_settings(tmp_path)
        repo = SiiRepository(settings.sii_db_path, auto_seed=True)
        server = create_mcp_server(repo=repo, settings=settings)

        tools = asyncio.run(server.list_tools())
        tool_names = {t.name for t in tools}
        assert tool_names == {
            "buscar_resoluciones_sii",
            "obtener_resolucion_sii",
            "verificar_empresa_lce",
            "validar_dte_xml_sii",
            "analizar_impacto_normativo",
        }

        raw_result = asyncio.run(
            server.call_tool("buscar_resoluciones_sii", {"query": "factoring", "limit": 3})
        )
        assert hasattr(raw_result, "content")
        first_text = getattr(raw_result.content[0], "text", "")
        parsed = json.loads(first_text)
        assert parsed["total"] >= 1
        assert any(item["numero"] == 92 for item in parsed["results"])

        dte_raw = asyncio.run(
            server.call_tool("validar_dte_xml_sii", {"xml_content": VALID_DTE_XML})
        )
        assert hasattr(dte_raw, "content")
        dte_parsed = json.loads(getattr(dte_raw.content[0], "text", ""))
        assert dte_parsed["valido"] is True
