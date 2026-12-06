"""Tests unitarios para validadores tributarios chilenos (RUT módulo 11 y DTE XML)."""

from sii_mcp_copilot.validators import normalizar_rut, validar_dte_xml, validar_rut

VALID_DTE_XML = """<?xml version="1.0" encoding="ISO-8859-1"?>
<DTE version="1.0" xmlns="http://www.sii.cl/SiiDte">
  <Documento ID="F100T33">
    <Encabezado>
      <IdDoc>
        <TipoDTE>33</TipoDTE>
        <Folio>100</Folio>
        <FchEmis>2026-04-15</FchEmis>
      </IdDoc>
      <Emisor>
        <RUTEmisor>76123456-0</RUTEmisor>
        <RznSoc>DEMO INTEGRACIONES ERP SPA</RznSoc>
      </Emisor>
      <Receptor>
        <RUTRecep>99555111-K</RUTRecep>
        <RznSocRecep>FINTECH FACTORING CHILE S.A.</RznSocRecep>
      </Receptor>
      <Totales>
        <MntNeto>100000</MntNeto>
        <TasaIVA>19</TasaIVA>
        <IVA>19000</IVA>
        <MntTotal>119000</MntTotal>
      </Totales>
    </Encabezado>
    <Detalle>
      <NroLinDet>1</NroLinDet>
      <NmbItem>Servicio de integración ERP</NmbItem>
      <MontoItem>100000</MontoItem>
    </Detalle>
    <TED version="1.0">
      <DD>
        <RE>76123456-0</RE>
        <TD>33</TD>
        <F>100</F>
      </DD>
      <FRMT algoritmo="SHA1withRSA">BASE64_SIGNATURE_MOCK==</FRMT>
    </TED>
  </Documento>
</DTE>
"""


class TestRutValidator:
    def test_valid_ruts(self) -> None:
        assert validar_rut("76.123.456-0") is True
        assert validar_rut("77.234.567-4") is True
        assert validar_rut("99.555.111-K") is True
        assert validar_rut("99555111k") is True
        assert validar_rut("78.901.234-2") is True

    def test_invalid_ruts(self) -> None:
        assert validar_rut("76.123.456-9") is False
        assert validar_rut("0-0") is False
        assert validar_rut("") is False
        assert validar_rut(None) is False
        assert validar_rut("ABC-1") is False

    def test_normalizar_rut(self) -> None:
        assert normalizar_rut("0076.123.456-0") == "76123456-0"
        assert normalizar_rut("99.555.111-k") == "99555111-K"


class TestDteXmlValidator:
    def test_valid_dte_with_namespace_and_ted(self) -> None:
        result = validar_dte_xml(VALID_DTE_XML)
        assert result.valido is True
        assert result.errores == 0
        assert result.advertencias == 0
        assert result.resumen.tipo_dte == 33
        assert result.resumen.folio == 100
        assert result.resumen.monto_total == 119000
        assert result.resumen.tiene_ted is True
        assert result.resumen.cantidad_items == 1

    def test_detects_iva_and_total_mismatch_and_invalid_rut(self) -> None:
        bad_xml = """<DTE><Documento>
          <Encabezado>
            <IdDoc><TipoDTE>33</TipoDTE><Folio>0</Folio><FchEmis>15-04-2026</FchEmis></IdDoc>
            <Emisor><RUTEmisor>76123456-9</RUTEmisor></Emisor>
            <Receptor><RUTRecep>99555111-K</RUTRecep></Receptor>
            <Totales><MntNeto>100000</MntNeto><TasaIVA>19</TasaIVA><IVA>15000</IVA><MntTotal>130000</MntTotal></Totales>
          </Encabezado>
          <Detalle><MontoItem>100000</MontoItem></Detalle>
        </Documento></DTE>"""
        result = validar_dte_xml(bad_xml)
        codes = {i.codigo for i in result.issues}
        assert result.valido is False
        assert "FOLIO_INVALIDO" in codes
        assert "FECHA_EMISION_INVALIDA" in codes
        assert "RUT_EMISOR_INVALIDO" in codes
        assert "IVA_DESCUADRADO" in codes
        assert "TOTAL_DESCUADRADO" in codes
        assert "TED_FALTANTE" in codes

    def test_detects_malformed_xml(self) -> None:
        result = validar_dte_xml("<DTE><unclosed>")
        assert result.valido is False
        assert result.issues[0].codigo == "XML_MALFORMADO"

    def test_detects_exento_with_iva(self) -> None:
        xml = """<DTE><Documento>
          <Encabezado>
            <IdDoc><TipoDTE>34</TipoDTE><Folio>55</Folio><FchEmis>2026-04-15</FchEmis></IdDoc>
            <Emisor><RUTEmisor>76123456-0</RUTEmisor></Emisor>
            <Receptor><RUTRecep>99555111-K</RUTRecep></Receptor>
            <Totales><MntNeto>50000</MntNeto><IVA>9500</IVA><MntTotal>59500</MntTotal></Totales>
          </Encabezado>
          <Detalle><MontoItem>50000</MontoItem></Detalle>
        </Documento></DTE>"""
        result = validar_dte_xml(xml)
        codes = {i.codigo for i in result.issues}
        assert "EXENTO_CON_IVA" in codes
