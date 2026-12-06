"""Contratos de datos Pydantic v2 para API REST y herramientas MCP."""

from typing import Literal

from pydantic import BaseModel, Field


class Resolution(BaseModel):
    clave: str = Field(..., description="Identificador único del archivo PDF (ej: reso45.pdf)")
    anio: int = Field(..., description="Año de publicación de la resolución")
    numero: int = Field(..., description="Número de resolución exenta SII")
    fecha: str = Field(default="", description="Fecha ISO YYYY-MM-DD")
    titulo: str = Field(..., description="Título oficial de la resolución")
    descripcion: str = Field(default="", description="Resumen o materia")
    fuente: str = Field(default="", description="Subdirección o unidad emisora")
    url: str = Field(default="", description="Enlace al PDF oficial del SII")
    texto: str = Field(default="", description="Texto extraído del PDF")


class ResolutionSearchHit(BaseModel):
    anio: int
    numero: int
    fecha: str
    titulo: str
    descripcion: str
    fuente: str
    url: str
    snippet: str = Field(default="", description="Fragmento relevante de la coincidencia")
    score: float = Field(default=0.0, description="Puntuación de relevancia BM25")


class ResolutionSearchResponse(BaseModel):
    query: str
    total: int
    results: list[ResolutionSearchHit]


class LceCompany(BaseModel):
    anio: int
    rut: str
    rut_normalizado: str
    razon_social: str
    numero_resolucion: str
    fecha_autorizacion: str


class LceCheckResponse(BaseModel):
    query: str
    rut_valido: bool | None = Field(
        default=None,
        description="Resultado de validación módulo 11 si la consulta tiene formato de RUT",
    )
    autorizada: bool
    coincidencias: list[LceCompany]


class DteValidationIssue(BaseModel):
    codigo: str = Field(..., description="Código de regla de validación (ej: RUT_EMISOR_INVALIDO)")
    severidad: Literal["error", "warning"]
    campo: str
    mensaje: str


class DteSummary(BaseModel):
    tipo_dte: int | None = None
    tipo_dte_nombre: str | None = None
    folio: int | None = None
    fecha_emision: str | None = None
    rut_emisor: str | None = None
    rut_receptor: str | None = None
    monto_neto: int = 0
    monto_exento: int = 0
    tasa_iva: float | None = None
    iva: int = 0
    monto_total: int = 0
    tiene_ted: bool = False
    cantidad_items: int = 0


class DteValidationRequest(BaseModel):
    xml_content: str = Field(
        ...,
        min_length=10,
        description="Contenido XML del Documento Tributario Electrónico (DTE) a validar",
    )


class DteValidationResponse(BaseModel):
    valido: bool
    errores: int
    advertencias: int
    resumen: DteSummary
    issues: list[DteValidationIssue]


class ImpactAnalysisRequest(BaseModel):
    consulta: str = Field(
        ...,
        min_length=3,
        description="Pregunta o escenario tributario/ERP a analizar (ej: 'cambios en guías de despacho electrónicas para SAP B1')",
    )
    erp_objetivo: str = Field(
        default="Multi-ERP (SAP B1 / Odoo / QAD)",
        description="ERP o ecosistema sobre el que se evalúa el impacto",
    )
    anio_desde: int | None = Field(default=None, ge=2006, le=2030)
    limite_fuentes: int = Field(default=5, ge=1, le=10)


class Citation(BaseModel):
    numero: int
    anio: int
    fecha: str
    titulo: str
    url: str


class ImpactAnalysisResponse(BaseModel):
    consulta: str
    erp_objetivo: str
    proveedor_ia: str
    nivel_impacto: Literal["alto", "medio", "bajo"]
    resumen_ejecutivo: str
    modulos_afectados: list[str]
    acciones_tecnicas: list[str]
    citas: list[Citation]


class IngestResponse(BaseModel):
    resoluciones_cargadas: int
    empresas_lce_cargadas: int
    fuente: str
