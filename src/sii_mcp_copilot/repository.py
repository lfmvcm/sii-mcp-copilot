"""Repositorio SQLite con índice FTS5 (BM25) compatible con salidas JSON de RevResol."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from sii_mcp_copilot.models import (
    IngestResponse,
    LceCheckResponse,
    LceCompany,
    Resolution,
    ResolutionSearchHit,
)
from sii_mcp_copilot.seed_data import SAMPLE_LCE_COMPANIES, SAMPLE_RESOLUTIONS
from sii_mcp_copilot.validators import normalizar_rut, validar_rut


class SiiRepository:
    """Gestiona almacenamiento local, búsqueda full-text FTS5 y consulta LCE."""

    def __init__(self, db_path: Path, auto_seed: bool = True) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        if auto_seed and self.count_resolutions() == 0:
            self.seed_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS resolutions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    clave TEXT UNIQUE NOT NULL,
                    anio INTEGER NOT NULL,
                    numero INTEGER NOT NULL,
                    fecha TEXT NOT NULL DEFAULT '',
                    titulo TEXT NOT NULL,
                    descripcion TEXT NOT NULL DEFAULT '',
                    fuente TEXT NOT NULL DEFAULT '',
                    url TEXT NOT NULL DEFAULT '',
                    texto TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS idx_resolutions_anio_num
                    ON resolutions (anio DESC, numero DESC);

                CREATE VIRTUAL TABLE IF NOT EXISTS resolutions_fts USING fts5(
                    titulo,
                    descripcion,
                    fuente,
                    texto,
                    content='resolutions',
                    content_rowid='id',
                    tokenize='unicode61 remove_diacritics 2'
                );

                CREATE TRIGGER IF NOT EXISTS resolutions_ai AFTER INSERT ON resolutions BEGIN
                    INSERT INTO resolutions_fts(rowid, titulo, descripcion, fuente, texto)
                    VALUES (new.id, new.titulo, new.descripcion, new.fuente, new.texto);
                END;

                CREATE TRIGGER IF NOT EXISTS resolutions_ad AFTER DELETE ON resolutions BEGIN
                    INSERT INTO resolutions_fts(resolutions_fts, rowid, titulo, descripcion, fuente, texto)
                    VALUES ('delete', old.id, old.titulo, old.descripcion, old.fuente, old.texto);
                END;

                CREATE TRIGGER IF NOT EXISTS resolutions_au AFTER UPDATE ON resolutions BEGIN
                    INSERT INTO resolutions_fts(resolutions_fts, rowid, titulo, descripcion, fuente, texto)
                    VALUES ('delete', old.id, old.titulo, old.descripcion, old.fuente, old.texto);
                    INSERT INTO resolutions_fts(rowid, titulo, descripcion, fuente, texto)
                    VALUES (new.id, new.titulo, new.descripcion, new.fuente, new.texto);
                END;

                CREATE TABLE IF NOT EXISTS lce_companies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    anio INTEGER NOT NULL,
                    rut TEXT NOT NULL,
                    rut_normalizado TEXT NOT NULL,
                    razon_social TEXT NOT NULL,
                    numero_resolucion TEXT NOT NULL DEFAULT '',
                    fecha_autorizacion TEXT NOT NULL DEFAULT '',
                    UNIQUE(anio, rut_normalizado)
                );

                CREATE INDEX IF NOT EXISTS idx_lce_rut
                    ON lce_companies (rut_normalizado);
                """
            )

    def count_resolutions(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM resolutions").fetchone()
            return int(row["c"]) if row else 0

    def count_lce_companies(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM lce_companies").fetchone()
            return int(row["c"]) if row else 0

    def upsert_resolutions(self, records: list[dict[str, Any]]) -> int:
        inserted = 0
        with self._connect() as conn:
            for item in records:
                numero = item.get("numero")
                if numero is None:
                    continue
                clave = str(item.get("clave") or f"reso{numero}_{item.get('anio', 0)}.pdf")
                conn.execute(
                    """
                    INSERT INTO resolutions (clave, anio, numero, fecha, titulo, descripcion, fuente, url, texto)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(clave) DO UPDATE SET
                        anio=excluded.anio,
                        numero=excluded.numero,
                        fecha=excluded.fecha,
                        titulo=excluded.titulo,
                        descripcion=excluded.descripcion,
                        fuente=excluded.fuente,
                        url=excluded.url,
                        texto=excluded.texto
                    """,
                    (
                        clave,
                        int(item.get("anio", 0)),
                        int(numero),
                        str(item.get("fecha") or ""),
                        str(item.get("titulo") or ""),
                        str(item.get("descripcion") or ""),
                        str(item.get("fuente") or ""),
                        str(item.get("url") or ""),
                        str(item.get("texto") or ""),
                    ),
                )
                inserted += 1
        return inserted

    def upsert_lce_companies(self, records: list[dict[str, Any]]) -> int:
        inserted = 0
        with self._connect() as conn:
            for item in records:
                rut = str(item.get("rut") or "").strip()
                rut_norm = normalizar_rut(rut)
                if not rut_norm:
                    continue
                conn.execute(
                    """
                    INSERT INTO lce_companies (anio, rut, rut_normalizado, razon_social, numero_resolucion, fecha_autorizacion)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(anio, rut_normalizado) DO UPDATE SET
                        rut=excluded.rut,
                        razon_social=excluded.razon_social,
                        numero_resolucion=excluded.numero_resolucion,
                        fecha_autorizacion=excluded.fecha_autorizacion
                    """,
                    (
                        int(item.get("anio", 0)),
                        rut,
                        rut_norm,
                        str(item.get("razon") or item.get("razon_social") or "").strip(),
                        str(item.get("nres") or item.get("numero_resolucion") or "").strip(),
                        str(item.get("fecha") or item.get("fecha_autorizacion") or "").strip(),
                    ),
                )
                inserted += 1
        return inserted

    def seed_defaults(self) -> IngestResponse:
        res_count = self.upsert_resolutions(SAMPLE_RESOLUTIONS)
        lce_count = self.upsert_lce_companies(SAMPLE_LCE_COMPANIES)
        return IngestResponse(
            resoluciones_cargadas=res_count,
            empresas_lce_cargadas=lce_count,
            fuente="seed_defaults",
        )

    def ingest_revresol_directory(self, data_dir: Path) -> IngestResponse:
        """Importa índices JSON generados por `lfmvcm/RevResol` (`resoluciones/index_AAAA.json` y `lce/lce_todos.json`)."""
        res_records: list[dict[str, Any]] = []
        lce_records: list[dict[str, Any]] = []

        resol_dir = data_dir / "resoluciones"
        if resol_dir.exists():
            for path in sorted(resol_dir.glob("index_*.json")):
                match = re.fullmatch(r"index_(\d{4})\.json", path.name)
                if not match:
                    continue
                anio = int(match.group(1))
                payload = json.loads(path.read_text(encoding="utf-8"))
                for clave, item in payload.items():
                    if not isinstance(item, dict):
                        continue
                    record = dict(item)
                    record["clave"] = f"{anio}_{clave}"
                    record["anio"] = anio
                    res_records.append(record)

        lce_all = data_dir / "lce" / "lce_todos.json"
        if lce_all.exists():
            payload = json.loads(lce_all.read_text(encoding="utf-8"))
            for anio_str, companies in payload.items():
                if not isinstance(companies, list):
                    continue
                anio = int(anio_str)
                for comp in companies:
                    if not isinstance(comp, dict):
                        continue
                    entry = dict(comp)
                    entry["anio"] = anio
                    lce_records.append(entry)

        res_count = self.upsert_resolutions(res_records)
        lce_count = self.upsert_lce_companies(lce_records)
        return IngestResponse(
            resoluciones_cargadas=res_count,
            empresas_lce_cargadas=lce_count,
            fuente=str(data_dir),
        )

    @staticmethod
    def _build_fts_query(raw_query: str) -> str:
        tokens = re.findall(r"[0-9A-Za-zÁÉÍÓÚáéíóúÑñ]+", raw_query)
        if not tokens:
            return ""
        # Usamos prefijos con OR/AND suave para tolerar consultas naturales en español
        unique = [t for t in dict.fromkeys(tokens) if len(t) >= 2]
        if not unique:
            unique = tokens
        return " OR ".join(f'"{t}"*' for t in unique[:10])

    def search_resolutions(
        self,
        query: str,
        anio_desde: int | None = None,
        anio_hasta: int | None = None,
        limit: int = 10,
    ) -> list[ResolutionSearchHit]:
        fts_query = self._build_fts_query(query)
        if not fts_query:
            return []

        clauses = ["resolutions_fts MATCH ?"]
        params: list[Any] = [fts_query]
        if anio_desde is not None:
            clauses.append("r.anio >= ?")
            params.append(anio_desde)
        if anio_hasta is not None:
            clauses.append("r.anio <= ?")
            params.append(anio_hasta)

        where_sql = " AND ".join(clauses)
        params.append(limit)

        sql = f"""
            SELECT
                r.anio,
                r.numero,
                r.fecha,
                r.titulo,
                r.descripcion,
                r.fuente,
                r.url,
                snippet(resolutions_fts, 3, '[', ']', '…', 24) AS snippet,
                bm25(resolutions_fts) AS rank
            FROM resolutions_fts
            JOIN resolutions r ON r.id = resolutions_fts.rowid
            WHERE {where_sql}
            ORDER BY rank ASC, r.anio DESC, r.numero DESC
            LIMIT ?
        """
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [
            ResolutionSearchHit(
                anio=row["anio"],
                numero=row["numero"],
                fecha=row["fecha"],
                titulo=row["titulo"],
                descripcion=row["descripcion"],
                fuente=row["fuente"],
                url=row["url"],
                snippet=row["snippet"] or row["descripcion"],
                score=round(abs(float(row["rank"])), 4),
            )
            for row in rows
        ]

    def get_resolution(self, numero: int, anio: int | None = None) -> Resolution | None:
        with self._connect() as conn:
            if anio is not None:
                row = conn.execute(
                    "SELECT * FROM resolutions WHERE numero = ? AND anio = ? LIMIT 1",
                    (numero, anio),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM resolutions WHERE numero = ? ORDER BY anio DESC LIMIT 1",
                    (numero,),
                ).fetchone()

        if not row:
            return None

        return Resolution(
            clave=row["clave"],
            anio=row["anio"],
            numero=row["numero"],
            fecha=row["fecha"],
            titulo=row["titulo"],
            descripcion=row["descripcion"],
            fuente=row["fuente"],
            url=row["url"],
            texto=row["texto"],
        )

    def check_lce(self, query: str, anio: int | None = None) -> LceCheckResponse:
        q = query.strip()
        looks_like_rut = bool(re.fullmatch(r"[0-9.\-kK]{6,14}", q))
        rut_norm = normalizar_rut(q) if looks_like_rut else ""
        rut_valido = validar_rut(q) if looks_like_rut else None

        clauses: list[str] = []
        params: list[Any] = []

        if rut_norm:
            clauses.append("rut_normalizado = ?")
            params.append(rut_norm)
        else:
            clauses.append("(LOWER(razon_social) LIKE ? OR rut LIKE ? OR numero_resolucion = ?)")
            like = f"%{q.lower()}%"
            params.extend([like, like, q])

        if anio is not None:
            clauses.append("anio = ?")
            params.append(anio)

        where_sql = " AND ".join(clauses)
        sql = f"""
            SELECT anio, rut, rut_normalizado, razon_social, numero_resolucion, fecha_autorizacion
            FROM lce_companies
            WHERE {where_sql}
            ORDER BY anio DESC, razon_social ASC
            LIMIT 25
        """
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        matches = [
            LceCompany(
                anio=row["anio"],
                rut=row["rut"],
                rut_normalizado=row["rut_normalizado"],
                razon_social=row["razon_social"],
                numero_resolucion=row["numero_resolucion"],
                fecha_autorizacion=row["fecha_autorizacion"],
            )
            for row in rows
        ]
        return LceCheckResponse(
            query=q,
            rut_valido=rut_valido,
            autorizada=len(matches) > 0,
            coincidencias=matches,
        )
