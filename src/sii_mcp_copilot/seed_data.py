"""Dataset de ejemplo (resoluciones normativas de referencia y empresas LCE sintéticas).

Permite ejecutar pruebas y demos inmediatas sin depender de scraping externo.
Los registros reales de RevResol pueden importarse en cualquier momento con `ingest_revresol_directory`.
"""

from typing import Any

SAMPLE_RESOLUTIONS: list[dict[str, Any]] = [
    {
        "clave": "reso11_2025.pdf",
        "anio": 2025,
        "numero": 11,
        "fecha": "2025-01-24",
        "titulo": "Resolución Exenta SII N° 11 del 24 de enero del 2025",
        "descripcion": "Actualiza validaciones de formato XML, esquemas XSD y timbraje electrónico (TED) para Documentos Tributarios Electrónicos (DTE) tipo 33, 34, 56 y 61.",
        "fuente": "SUBDIRECCIÓN DE ASISTENCIA AL CONTRIBUYENTE",
        "url": "https://www.sii.cl/normativa_legislacion/resoluciones/2025/reso11.pdf",
        "texto": (
            "Se actualizan las reglas de validación técnica del formato XML para Facturas Electrónicas (Tipo 33), "
            "Facturas Exentas (Tipo 34), Notas de Débito (Tipo 56) y Notas de Crédito (Tipo 61). "
            "Los emisores que integren ERPs mediante conectores REST o SOAP deben asegurar la cuadratura exacta "
            "entre MntNeto, tasa IVA 19%, MntExe y MntTotal, además de la presencia íntegra del Timbre Electrónico "
            "del DTE (TED) con nodos DD y FRMT firmados digitalmente."
        ),
    },
    {
        "clave": "reso38_2025.pdf",
        "anio": 2025,
        "numero": 38,
        "fecha": "2025-03-19",
        "titulo": "Resolución Exenta SII N° 38 del 19 de marzo del 2025",
        "descripcion": "Establece estándares de trazabilidad y emisión obligatoria en línea de Guías de Despacho Electrónicas (Tipo 52) para traslado de mercaderías.",
        "fuente": "SUBDIRECCIÓN DE FISCALIZACIÓN",
        "url": "https://www.sii.cl/normativa_legislacion/resoluciones/2025/reso38.pdf",
        "texto": (
            "Las Guías de Despacho Electrónicas (DTE Tipo 52) deben emitirse con validación directa vía Web Services "
            "antes del inicio del transporte de mercaderías desde bodegas y centros de distribución. "
            "Se exige consistencia entre el RUT emisor, RUT receptor, código de tipo de traslado y el respaldo "
            "impreso o digital con timbre TED verificable en terreno."
        ),
    },
    {
        "clave": "reso64_2025.pdf",
        "anio": 2025,
        "numero": 64,
        "fecha": "2025-06-12",
        "titulo": "Resolución Exenta SII N° 64 del 12 de junio del 2025",
        "descripcion": "Imparte instrucciones sobre generación, cuadratura y envío de Libros Contables Electrónicos (LCE: Diario, Mayor y Balance).",
        "fuente": "SUBDIRECCIÓN NORMATIVA",
        "url": "https://www.sii.cl/normativa_legislacion/resoluciones/2025/reso64.pdf",
        "texto": (
            "Los contribuyentes autorizados en el modelo de Libros Contables Electrónicos (LCE) deberán remitir "
            "sus envíos de Libro Diario, Libro Mayor y Balance garantizando cuadratura contable entre Debe y Haber, "
            "integridad del RUT contribuyente y validación contra la nómina vigente de empresas autorizadas LCE. "
            "Los archivos planos o XML exportados desde sistemas ERP como SAP Business One, Odoo o QAD deben "
            "mantener consistencia de fechas, cuentas y totales."
        ),
    },
    {
        "clave": "reso92_2025.pdf",
        "anio": 2025,
        "numero": 92,
        "fecha": "2025-09-05",
        "titulo": "Resolución Exenta SII N° 92 del 5 de septiembre del 2025",
        "descripcion": "Regula la cesión electrónica de créditos (AEC / Factoring) y acuses de recibo en el Registro de Compras y Ventas (RCV).",
        "fuente": "SUBDIRECCIÓN DE ASISTENCIA AL CONTRIBUYENTE",
        "url": "https://www.sii.cl/normativa_legislacion/resoluciones/2025/reso92.pdf",
        "texto": (
            "Se precisan los plazos legales de 8 días corridos para reclamo o aceptación de facturas electrónicas "
            "cedibles en operaciones de factoring y financiamiento. Las plataformas fintech y tesorerías corporativas "
            "deben conciliar el Archivo Electrónico de Cesión (AEC) con los estados del Registro de Compras y Ventas "
            "(RCV) antes de liquidar pagos o cesiones de facturas."
        ),
    },
    {
        "clave": "reso14_2026.pdf",
        "anio": 2026,
        "numero": 14,
        "fecha": "2026-02-18",
        "titulo": "Resolución Exenta SII N° 14 del 18 de febrero del 2026",
        "descripcion": "Refuerza controles de administración de folios CAF, rechazo de duplicados y monitoreo de APIs de facturación electrónica.",
        "fuente": "SUBDIRECCIÓN DE TECNOLOGÍAS DE LA INFORMACIÓN",
        "url": "https://www.sii.cl/normativa_legislacion/resoluciones/2026/reso14.pdf",
        "texto": (
            "Los emisores de DTE deberán implementar controles preventivos de rangos de folios CAF, alertas de "
            "agotamiento y mecanismos idempotentes de reintento ante timeouts en Web Services del SII. "
            "El envío reiterado de folios duplicados o sin timbre CAF vigente generará rechazo automático "
            "con obligación de conciliación en base de datos y reporte de auditoría."
        ),
    },
]

# Empresas sintéticas con RUTs válidos (módulo 11) exclusivamente para demostración y pruebas
SAMPLE_LCE_COMPANIES: list[dict[str, Any]] = [
    {
        "anio": 2025,
        "rut": "76.123.456-0",
        "razon": "DEMO INTEGRACIONES ERP SPA",
        "nres": "12",
        "fecha": "15-01-2025",
    },
    {
        "anio": 2025,
        "rut": "77.234.567-4",
        "razon": "COMERCIAL ANDINA LOGISTICA LTDA",
        "nres": "29",
        "fecha": "04-03-2025",
    },
    {
        "anio": 2025,
        "rut": "99.555.111-K",
        "razon": "FINTECH FACTORING CHILE S.A.",
        "nres": "44",
        "fecha": "22-05-2025",
    },
    {
        "anio": 2026,
        "rut": "78.901.234-2",
        "razon": "SERVICIOS TECNOLOGICOS DEL SUR SPA",
        "nres": "07",
        "fecha": "10-02-2026",
    },
]
