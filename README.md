# SII-MCP Copilot

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-OpenAPI%203.1-009688.svg)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/Protocol-Model%20Context%20Protocol-6366f1.svg)](https://modelcontextprotocol.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED.svg)](Dockerfile)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Servidor Model Context Protocol (MCP) + API REST en FastAPI** especializado en normativa tributaria del **Servicio de Impuestos Internos (SII) de Chile**, diseñado como extensión agéntica sobre los índices públicos generados por **[RevResol](https://github.com/lfmvcm/RevResol)**.

Permite que agentes de IA (Antigravity, Claude Desktop, OpenCode, Cursor) y aplicaciones ERP consulten resoluciones del SII mediante búsqueda *full-text* **SQLite FTS5 (BM25)**, verifiquen empresas autorizadas **LCE**, validen documentos **DTE XML** (RUT módulo 11, IVA 19%, cuadratura y timbre TED) y generen **análisis estructurados de impacto normativo**.

---

## Arquitectura

```mermaid
flowchart LR
    RevResol["RevResol JSON Indexes<br/>(Resoluciones + Nómina LCE)"] -->|Ingesta / Auto-Seed| DB["SQLite + FTS5 (BM25)<br/>(sii_copilot.db)"]
    DB --> Core["Core Domain Engine<br/>(Search · LCE · Validador DTE/RUT)"]
    Core --> Analyzer["Impact Analyzer<br/>(Gemini / OpenAI / Heurístico)"]
    Core --> FastAPI["FastAPI REST + Swagger<br/>(:8000/docs)"]
    Analyzer --> FastAPI
    Core --> MCP["MCPServer v2 (stdio)<br/>(5 Tools + 1 Resource)"]
    Analyzer --> MCP
    MCP --> Agents["Agentes IA<br/>(Antigravity · Claude · OpenCode)"]
```

---

## Capacidades Principales

### 1. Servidor MCP Oficial (`stdio`)
Expone **5 herramientas** listas para consumo por agentes autónomos:
- `buscar_resoluciones_sii`: búsqueda *full-text* con ranking BM25, filtros por rango de años y fragmentos destacados.
- `obtener_resolucion_sii`: recuperación completa de una resolución por número y año.
- `verificar_empresa_lce`: consulta por RUT o razón social en la nómina LCE + validación de dígito verificador módulo 11.
- `validar_dte_xml_sii`: auditoría de XML DTE (`TipoDTE`, `Folio`, `FchEmis`, RUT emisor/receptor, cuadratura Neto + IVA 19% + Exento = Total, suma de detalles y nodo `<TED>`).
- `analizar_impacto_normativo`: genera una evaluación estructurada (`alto` / `medio` / `bajo`), módulos ERP afectados, checklist técnico y citas verificables a las resoluciones encontradas.

### 2. API REST con Contratos Pydantic v2 & OpenAPI
- `GET /health` — Estado del servicio e índices cargados.
- `GET /api/v1/resoluciones/search?q=...` — Búsqueda FTS5 con snippets.
- `GET /api/v1/resoluciones/{numero}` — Detalle completo de una resolución.
- `GET /api/v1/lce/check?q=...` — Validación RUT módulo 11 + consulta LCE.
- `POST /api/v1/dte/validate` — Validador estructural y aritmético de DTE XML.
- `POST /api/v1/analyze-impact` — Análisis de impacto normativo (modo heurístico offline por defecto o **Gemini / OpenAI** vía `.env`).
- `POST /api/v1/ingest/revresol` — Importa directamente la carpeta `data/` generada por `lfmvcm/RevResol`.

---

## Inicio Rápido

### Opción 1: Con `uv` (recomendado)
```bash
git clone https://github.com/lfmvcm/sii-mcp-copilot.git
cd sii-mcp-copilot

uv venv
uv pip install -e ".[dev]"

# Ejecutar suite de tests y linting
uv run pytest
uv run ruff check .

# Levantar API REST + Swagger UI en http://127.0.0.1:8000/docs
uv run sii-mcp-api
```

### Opción 2: Con Docker Compose
```bash
docker compose up --build
# Swagger UI disponible en http://localhost:8000/docs
```

---

## Conexión en Clientes MCP (Antigravity / Claude Desktop / OpenCode)

Agrega la siguiente entrada en tu configuración `mcpServers`:

```json
{
  "mcpServers": {
    "sii-mcp-copilot": {
      "command": "uv",
      "args": [
        "--directory",
        "/ruta/a/sii-mcp-copilot",
        "run",
        "sii-mcp-server"
      ],
      "env": {
        "LLM_PROVIDER": "heuristic"
      }
    }
  }
}
```

> Para activar salidas estructuradas con **Gemini** u **OpenAI**, copia `.env.example` a `.env` y define `LLM_PROVIDER=gemini` (con `GEMINI_API_KEY`) o `LLM_PROVIDER=openai` (con `OPENAI_API_KEY`). Sin clave configurada, el motor heurístico determinístico garantiza ejecución offline inmediata.

---

## Ejemplos rápidos (`curl`)

```bash
# 1. Buscar resoluciones sobre guías de despacho electrónicas
curl "http://127.0.0.1:8000/api/v1/resoluciones/search?q=guia+despacho"

# 2. Verificar autorización LCE y RUT módulo 11
curl "http://127.0.0.1:8000/api/v1/lce/check?q=76.123.456-0"

# 3. Analizar impacto normativo sobre SAP Business One
curl -X POST "http://127.0.0.1:8000/api/v1/analyze-impact" \
  -H "Content-Type: application/json" \
  -d '{"consulta": "folios CAF y timbraje TED", "erp_objetivo": "SAP Business One"}'
```

---

## Ecosistema Relacionado

- **[RevResol](https://github.com/lfmvcm/RevResol)** — Monitor automatizado de resoluciones del SII y nómina LCE que alimenta los índices JSON consumidos por este proyecto.
- **[Portafolio Web](https://lfmvcm.github.io)** — Casos de estudio de arquitectura, trayectoria y enfoque técnico híbrido.

## Autor y Licencia

**Luis Felipe Muñoz Valenzuela** — [LinkedIn](https://www.linkedin.com/in/luis-felipe-valenzuela/) · [GitHub](https://github.com/lfmvcm) · [Portafolio](https://lfmvcm.github.io)  
Distribuido bajo licencia [MIT](LICENSE).
