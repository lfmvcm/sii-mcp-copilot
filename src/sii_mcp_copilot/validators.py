"""Validadores de dominio tributario chileno: RUT módulo 11 y DTE XML."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date

from sii_mcp_copilot.models import (
    DteSummary,
    DteValidationIssue,
    DteValidationResponse,
)

TIPOS_DTE_VALIDOS: dict[int, str] = {
    33: "Factura Electrónica",
    34: "Factura No Afecta o Exenta Electrónica",
    39: "Boleta Electrónica",
    41: "Boleta Exenta Electrónica",
    43: "Liquidación Factura Electrónica",
    46: "Factura de Compra Electrónica",
    52: "Guía de Despacho Electrónica",
    56: "Nota de Débito Electrónica",
    61: "Nota de Crédito Electrónica",
    110: "Factura de Exportación Electrónica",
    111: "Nota de Débito de Exportación Electrónica",
    112: "Nota de Crédito de Exportación Electrónica",
}

TIPOS_EXENTOS = {34, 41, 110, 111, 112}


def normalizar_rut(rut: str | None) -> str:
    """Normaliza un RUT chileno eliminando puntos, guiones y ceros iniciales."""
    cleaned = re.sub(r"[^0-9kK]", "", str(rut or "")).upper()
    if len(cleaned) < 2:
        return ""
    cuerpo = cleaned[:-1].lstrip("0") or "0"
    dv = cleaned[-1]
    return f"{cuerpo}-{dv}"


def calcular_dv_rut(cuerpo: str) -> str:
    """Calcula dígito verificador de RUT chileno mediante algoritmo módulo 11."""
    suma = 0
    factor = 2
    for ch in reversed(cuerpo):
        suma += int(ch) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def validar_rut(rut: str | None) -> bool:
    """Valida formato y dígito verificador módulo 11 de un RUT chileno."""
    norm = normalizar_rut(rut)
    if not norm or "-" not in norm:
        return False
    cuerpo, dv = norm.split("-", 1)
    if not cuerpo.isdigit() or not (1 <= len(cuerpo) <= 9):
        return False
    if int(cuerpo) == 0:
        return False
    return calcular_dv_rut(cuerpo) == dv


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _find_child(parent: ET.Element | None, name: str) -> ET.Element | None:
    if parent is None:
        return None
    for child in parent:
        if _strip_ns(child.tag) == name:
            return child
    return None


def _find_descendant(root: ET.Element, name: str) -> ET.Element | None:
    for elem in root.iter():
        if _strip_ns(elem.tag) == name:
            return elem
    return None


def _find_all_children(parent: ET.Element | None, name: str) -> list[ET.Element]:
    if parent is None:
        return []
    return [child for child in parent if _strip_ns(child.tag) == name]


def _text(elem: ET.Element | None) -> str:
    if elem is None or elem.text is None:
        return ""
    return elem.text.strip()


def _parse_int(value: str) -> int | None:
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _parse_float(value: str) -> float | None:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def validar_dte_xml(xml_content: str) -> DteValidationResponse:
    """Valida estructura básica, RUTs, fechas, cuadratura IVA/totales y TED de un XML DTE."""
    issues: list[DteValidationIssue] = []
    resumen = DteSummary()

    try:
        root = ET.fromstring(xml_content.strip())
    except ET.ParseError as exc:
        issues.append(
            DteValidationIssue(
                codigo="XML_MALFORMADO",
                severidad="error",
                campo="xml",
                mensaje=f"No se pudo parsear el XML: {exc}",
            )
        )
        return DteValidationResponse(
            valido=False,
            errores=1,
            advertencias=0,
            resumen=resumen,
            issues=issues,
        )

    documento = _find_descendant(root, "Documento")
    if documento is None:
        issues.append(
            DteValidationIssue(
                codigo="NODO_DOCUMENTO_FALTANTE",
                severidad="error",
                campo="Documento",
                mensaje="No se encontró el nodo <Documento> requerido por el esquema DTE del SII.",
            )
        )
        return DteValidationResponse(
            valido=False,
            errores=1,
            advertencias=0,
            resumen=resumen,
            issues=issues,
        )

    encabezado = _find_child(documento, "Encabezado")
    id_doc = _find_child(encabezado, "IdDoc")
    emisor = _find_child(encabezado, "Emisor")
    receptor = _find_child(encabezado, "Receptor")
    totales = _find_child(encabezado, "Totales")

    # 1. TipoDTE
    tipo_raw = _text(_find_child(id_doc, "TipoDTE"))
    tipo_dte = _parse_int(tipo_raw)
    resumen.tipo_dte = tipo_dte
    if tipo_dte is None or tipo_dte not in TIPOS_DTE_VALIDOS:
        issues.append(
            DteValidationIssue(
                codigo="TIPO_DTE_INVALIDO",
                severidad="error",
                campo="Encabezado/IdDoc/TipoDTE",
                mensaje=f"TipoDTE '{tipo_raw}' no corresponde a un código DTE SII soportado.",
            )
        )
    else:
        resumen.tipo_dte_nombre = TIPOS_DTE_VALIDOS[tipo_dte]

    # 2. Folio
    folio_raw = _text(_find_child(id_doc, "Folio"))
    folio = _parse_int(folio_raw)
    resumen.folio = folio
    if folio is None or folio <= 0:
        issues.append(
            DteValidationIssue(
                codigo="FOLIO_INVALIDO",
                severidad="error",
                campo="Encabezado/IdDoc/Folio",
                mensaje=f"El folio '{folio_raw}' debe ser un entero positivo.",
            )
        )

    # 3. Fecha emisión
    fch_emis = _text(_find_child(id_doc, "FchEmis"))
    resumen.fecha_emision = fch_emis or None
    if not fch_emis:
        issues.append(
            DteValidationIssue(
                codigo="FECHA_EMISION_FALTANTE",
                severidad="error",
                campo="Encabezado/IdDoc/FchEmis",
                mensaje="Falta el campo obligatorio FchEmis (YYYY-MM-DD).",
            )
        )
    else:
        try:
            date.fromisoformat(fch_emis)
        except ValueError:
            issues.append(
                DteValidationIssue(
                    codigo="FECHA_EMISION_INVALIDA",
                    severidad="error",
                    campo="Encabezado/IdDoc/FchEmis",
                    mensaje=f"Fecha '{fch_emis}' no cumple formato ISO YYYY-MM-DD.",
                )
            )

    # 4. RUT Emisor y Receptor
    rut_emisor = _text(_find_child(emisor, "RUTEmisor"))
    resumen.rut_emisor = rut_emisor or None
    if not validar_rut(rut_emisor):
        issues.append(
            DteValidationIssue(
                codigo="RUT_EMISOR_INVALIDO",
                severidad="error",
                campo="Encabezado/Emisor/RUTEmisor",
                mensaje=f"RUTEmisor '{rut_emisor}' no supera validación módulo 11.",
            )
        )

    rut_receptor = _text(_find_child(receptor, "RUTRecep"))
    resumen.rut_receptor = rut_receptor or None
    if not validar_rut(rut_receptor):
        issues.append(
            DteValidationIssue(
                codigo="RUT_RECEPTOR_INVALIDO",
                severidad="error",
                campo="Encabezado/Receptor/RUTRecep",
                mensaje=f"RUTRecep '{rut_receptor}' no supera validación módulo 11.",
            )
        )

    # 5. Cuadratura Totales e IVA
    mnt_neto = _parse_int(_text(_find_child(totales, "MntNeto"))) or 0
    mnt_exe = _parse_int(_text(_find_child(totales, "MntExe"))) or 0
    tasa_iva = _parse_float(_text(_find_child(totales, "TasaIVA")))
    iva = _parse_int(_text(_find_child(totales, "IVA"))) or 0
    mnt_total = _parse_int(_text(_find_child(totales, "MntTotal")))

    resumen.monto_neto = mnt_neto
    resumen.monto_exento = mnt_exe
    resumen.tasa_iva = tasa_iva
    resumen.iva = iva
    resumen.monto_total = mnt_total or 0

    if mnt_total is None or mnt_total < 0:
        issues.append(
            DteValidationIssue(
                codigo="MONTO_TOTAL_INVALIDO",
                severidad="error",
                campo="Encabezado/Totales/MntTotal",
                mensaje="Falta MntTotal o contiene un valor inválido.",
            )
        )
    else:
        if tipo_dte not in TIPOS_EXENTOS and mnt_neto > 0:
            tasa_efectiva = tasa_iva if tasa_iva is not None else 19.0
            if tasa_iva is not None and abs(tasa_iva - 19.0) > 0.01:
                issues.append(
                    DteValidationIssue(
                        codigo="TASA_IVA_INUSUAL",
                        severidad="warning",
                        campo="Encabezado/Totales/TasaIVA",
                        mensaje=f"TasaIVA={tasa_iva}% difiere de la tasa estándar vigente en Chile (19%).",
                    )
                )
            iva_esperado = round(mnt_neto * (tasa_efectiva / 100.0))
            if abs(iva - iva_esperado) > 1:
                issues.append(
                    DteValidationIssue(
                        codigo="IVA_DESCUADRADO",
                        severidad="error",
                        campo="Encabezado/Totales/IVA",
                        mensaje=(
                            f"IVA informado ({iva}) difiere del esperado ({iva_esperado}) "
                            f"para MntNeto={mnt_neto} con tasa {tasa_efectiva}%."
                        ),
                    )
                )

        if tipo_dte in TIPOS_EXENTOS and (mnt_neto > 0 or iva > 0):
            issues.append(
                DteValidationIssue(
                    codigo="EXENTO_CON_IVA",
                    severidad="error",
                    campo="Encabezado/Totales",
                    mensaje=f"TipoDTE {tipo_dte} es exento y no debe declarar MntNeto ni IVA.",
                )
            )

        total_esperado = mnt_neto + mnt_exe + iva
        if abs(mnt_total - total_esperado) > 1:
            issues.append(
                DteValidationIssue(
                    codigo="TOTAL_DESCUADRADO",
                    severidad="error",
                    campo="Encabezado/Totales/MntTotal",
                    mensaje=(
                        f"MntTotal ({mnt_total}) no cuadra con "
                        f"MntNeto ({mnt_neto}) + MntExe ({mnt_exe}) + IVA ({iva}) = {total_esperado}."
                    ),
                )
            )

    # 6. Detalles
    detalles = _find_all_children(documento, "Detalle")
    resumen.cantidad_items = len(detalles)
    if not detalles:
        issues.append(
            DteValidationIssue(
                codigo="DETALLE_FALTANTE",
                severidad="error",
                campo="Documento/Detalle",
                mensaje="El DTE debe contener al menos una línea <Detalle>.",
            )
        )
    else:
        suma_items = 0
        for idx, det in enumerate(detalles, start=1):
            monto_item = _parse_int(_text(_find_child(det, "MontoItem")))
            if monto_item is None or monto_item < 0:
                issues.append(
                    DteValidationIssue(
                        codigo="MONTO_ITEM_INVALIDO",
                        severidad="error",
                        campo=f"Documento/Detalle[{idx}]/MontoItem",
                        mensaje=f"Línea {idx} sin MontoItem válido.",
                    )
                )
            else:
                suma_items += monto_item
        base_esperada = mnt_neto + mnt_exe
        if base_esperada > 0 and abs(suma_items - base_esperada) > 1:
            issues.append(
                DteValidationIssue(
                    codigo="DETALLE_VS_TOTALES_DESCUADRADO",
                    severidad="warning",
                    campo="Documento/Detalle",
                    mensaje=(
                        f"La suma de MontoItem ({suma_items}) difiere de MntNeto+MntExe ({base_esperada}). "
                        "Verifica descuentos o recargos globales (DscRcgGlobal)."
                    ),
                )
            )

    # 7. Timbre Electrónico (TED)
    ted = _find_child(documento, "TED")
    if ted is None:
        issues.append(
            DteValidationIssue(
                codigo="TED_FALTANTE",
                severidad="warning",
                campo="Documento/TED",
                mensaje="No se encontró nodo <TED>. Requerido antes de timbraje y envío definitivo al SII.",
            )
        )
    else:
        dd = _find_child(ted, "DD")
        frmt = _find_child(ted, "FRMT")
        if dd is None or frmt is None or not _text(frmt):
            issues.append(
                DteValidationIssue(
                    codigo="TED_INCOMPLETO",
                    severidad="error",
                    campo="Documento/TED",
                    mensaje="El nodo <TED> está presente pero carece de <DD> o firma <FRMT>.",
                )
            )
        else:
            resumen.tiene_ted = True

    errores = sum(1 for item in issues if item.severidad == "error")
    advertencias = sum(1 for item in issues if item.severidad == "warning")
    return DteValidationResponse(
        valido=errores == 0,
        errores=errores,
        advertencias=advertencias,
        resumen=resumen,
        issues=issues,
    )
