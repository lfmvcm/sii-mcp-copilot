"""Motor de análisis de impacto normativo con soporte Gemini/OpenAI y modo heurístico offline."""

from __future__ import annotations

import json
from typing import Any, Literal

import httpx

from sii_mcp_copilot.config import Settings
from sii_mcp_copilot.models import (
    Citation,
    ImpactAnalysisRequest,
    ImpactAnalysisResponse,
    ResolutionSearchHit,
)
from sii_mcp_copilot.repository import SiiRepository

MODULE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Facturación Electrónica (DTE / XSD / TED)": ("dte", "factura", "xml", "xsd", "ted", "nota de crédito", "nota de débito"),
    "Guías de Despacho & Logística (Tipo 52)": ("guía", "guia", "despacho", "traslado", "bodega", "tipo 52"),
    "Libros Contables Electrónicos (LCE)": ("lce", "diario", "mayor", "balance", "libro contable"),
    "Fintech, Factoring & RCV": ("factoring", "cesión", "cesion", "aec", "rcv", "acuse", "concili"),
    "Administración de Folios CAF & Resiliencia API": ("caf", "folio", "duplicado", "reintento", "web service", "timeout"),
}


def _heuristic_analysis(
    request: ImpactAnalysisRequest,
    hits: list[ResolutionSearchHit],
) -> ImpactAnalysisResponse:
    corpus = " ".join(
        f"{request.consulta} {h.titulo} {h.descripcion} {h.snippet}" for h in hits
    ).lower()

    modulos: list[str] = []
    for module_name, keywords in MODULE_KEYWORDS.items():
        if any(k in corpus for k in keywords):
            modulos.append(module_name)

    if not modulos:
        modulos = [f"Integración General ({request.erp_objetivo})", "Cumplimiento Normativo SII"]

    high_terms = ("obligatoria", "rechazo", "cuadratura", "ted", "caf", "duplicado", "8 días")
    nivel: Literal["alto", "medio", "bajo"]
    if hits and any(t in corpus for t in high_terms):
        nivel = "alto"
    elif hits:
        nivel = "medio"
    else:
        nivel = "bajo"

    acciones: list[str] = [
        f"Revisar contratos de interfaz y mapeos de campos en {request.erp_objetivo} contra las resoluciones citadas.",
    ]
    if any("DTE" in m for m in modulos):
        acciones.append("Ejecutar pruebas de validación XSD, cuadratura Neto/IVA/Total y firma TED en ambiente de certificación SII.")
    if any("Guías" in m for m in modulos):
        acciones.append("Verificar emisión previa al despacho y conectividad directa con Web Services del SII en centros de distribución.")
    if any("LCE" in m for m in modulos):
        acciones.append("Validar cuadratura Debe/Haber, RUT contribuyente y vigencia en nómina LCE antes del envío mensual.")
    if any("Factoring" in m for m in modulos):
        acciones.append("Conciliar estados AEC/RCV y plazos de reclamo de 8 días corridos en el motor financiero/tesorería.")
    if any("CAF" in m for m in modulos):
        acciones.append("Implementar alertas de agotamiento de folios CAF y manejo idempotente de reintentos con auditoría SQL.")
    acciones.append("Documentar casos UAT y evidencia de certificación antes del paso a producción.")

    citas = [
        Citation(
            numero=h.numero,
            anio=h.anio,
            fecha=h.fecha,
            titulo=h.titulo,
            url=h.url,
        )
        for h in hits
    ]

    if hits:
        nums = ", ".join(f"Res. Ex. N° {h.numero}/{h.anio}" for h in hits[:3])
        resumen = (
            f"Se identificaron {len(hits)} resolución(es) relevante(s) ({nums}) con impacto {nivel.upper()} "
            f"sobre {request.erp_objetivo}. Los principales focos técnicos cubren: {', '.join(modulos[:3])}."
        )
    else:
        resumen = (
            f"No se encontraron resoluciones indexadas que coincidan directamente con '{request.consulta}'. "
            "Se recomienda actualizar el índice desde RevResol o ampliar los términos de búsqueda."
        )

    return ImpactAnalysisResponse(
        consulta=request.consulta,
        erp_objetivo=request.erp_objetivo,
        proveedor_ia="heuristic-offline",
        nivel_impacto=nivel,
        resumen_ejecutivo=resumen,
        modulos_afectados=modulos,
        acciones_tecnicas=acciones,
        citas=citas,
    )


def _build_llm_prompt(request: ImpactAnalysisRequest, hits: list[ResolutionSearchHit]) -> str:
    sources_text = "\n".join(
        f"- Res. Ex. N° {h.numero}/{h.anio} ({h.fecha}): {h.titulo}. {h.descripcion} | Extracto: {h.snippet}"
        for h in hits
    )
    return (
        "Eres un arquitecto senior de integraciones ERP y normativa tributaria chilena (SII/DTE/LCE).\n"
        f"Consulta: {request.consulta}\n"
        f"ERP objetivo: {request.erp_objetivo}\n"
        f"Resoluciones relevantes:\n{sources_text}\n\n"
        "Devuelve SOLO un objeto JSON válido con las claves exactas:\n"
        '{"nivel_impacto": "alto|medio|bajo", "resumen_ejecutivo": "string", '
        '"modulos_afectados": ["string"], "acciones_tecnicas": ["string"]}'
    )


def _call_gemini(settings: Settings, prompt: str) -> dict[str, Any] | None:
    if not settings.gemini_api_key:
        return None
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError):
        return None


def _call_openai(settings: Settings, prompt: str) -> dict[str, Any] | None:
    if not settings.openai_api_key:
        return None
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    payload = {
        "model": settings.openai_model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"]
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError):
        return None


def analyze_normative_impact(
    repo: SiiRepository,
    settings: Settings,
    request: ImpactAnalysisRequest,
) -> ImpactAnalysisResponse:
    """Combina recuperación FTS5 sobre resoluciones del SII con análisis estructurado."""
    hits = repo.search_resolutions(
        query=request.consulta,
        anio_desde=request.anio_desde,
        limit=request.limite_fuentes,
    )

    llm_data: dict[str, Any] | None = None
    provider_used = "heuristic-offline"

    if hits and settings.llm_provider == "gemini" and settings.gemini_api_key:
        llm_data = _call_gemini(settings, _build_llm_prompt(request, hits))
        if llm_data:
            provider_used = f"gemini:{settings.gemini_model}"
    elif hits and settings.llm_provider == "openai" and settings.openai_api_key:
        llm_data = _call_openai(settings, _build_llm_prompt(request, hits))
        if llm_data:
            provider_used = f"openai:{settings.openai_model}"

    if llm_data:
        nivel_raw = str(llm_data.get("nivel_impacto", "medio")).lower()
        nivel: Literal["alto", "medio", "bajo"] = (
            nivel_raw if nivel_raw in ("alto", "medio", "bajo") else "medio"  # type: ignore[assignment]
        )
        return ImpactAnalysisResponse(
            consulta=request.consulta,
            erp_objetivo=request.erp_objetivo,
            proveedor_ia=provider_used,
            nivel_impacto=nivel,
            resumen_ejecutivo=str(llm_data.get("resumen_ejecutivo", "")),
            modulos_afectados=[str(x) for x in llm_data.get("modulos_afectados", [])],
            acciones_tecnicas=[str(x) for x in llm_data.get("acciones_tecnicas", [])],
            citas=[
                Citation(
                    numero=h.numero,
                    anio=h.anio,
                    fecha=h.fecha,
                    titulo=h.titulo,
                    url=h.url,
                )
                for h in hits
            ],
        )

    return _heuristic_analysis(request, hits)
