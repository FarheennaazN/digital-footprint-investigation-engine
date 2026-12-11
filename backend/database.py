import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from config import DATABASE_DIR, DATABASE_PATH


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted cleanly to seconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: str = DATABASE_PATH) -> sqlite3.Connection:
    """Create and configure a SQLite database connection."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str = DATABASE_PATH) -> None:
    """Initialize SQLite tables if they do not exist."""
    os.makedirs(DATABASE_DIR, exist_ok=True)
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'Analyst',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS investigations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                target_url TEXT,
                source_type TEXT NOT NULL,
                summary TEXT NOT NULL,
                risk_score REAL NOT NULL DEFAULT 0.0,
                risk_level TEXT NOT NULL DEFAULT 'Low',
                status TEXT NOT NULL DEFAULT 'Completed',
                created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL,
                verified_facts_json TEXT NOT NULL DEFAULT '[]',
                ai_assessment_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
                entity_type TEXT NOT NULL,
                name TEXT NOT NULL,
                url TEXT,
                platform_or_domain TEXT,
                published_at TEXT,
                risk_score REAL NOT NULL DEFAULT 0.0,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS relationships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
                source_entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                target_entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                relationship_type TEXT NOT NULL,
                strength REAL NOT NULL DEFAULT 0.5,
                description TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
                entity_id INTEGER REFERENCES entities(id) ON DELETE SET NULL,
                claim_text TEXT NOT NULL,
                keywords TEXT NOT NULL DEFAULT '',
                epistemic_status TEXT NOT NULL DEFAULT 'Allegation / Unverified Claim',
                similarity_score REAL NOT NULL DEFAULT 0.0,
                cluster_label TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                investigation_id INTEGER NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
                claim_id INTEGER REFERENCES claims(id) ON DELETE SET NULL,
                source_url TEXT NOT NULL,
                source_title TEXT NOT NULL,
                source_type TEXT NOT NULL,
                excerpt TEXT NOT NULL,
                stance TEXT NOT NULL DEFAULT 'Contextual',
                epistemic_category TEXT NOT NULL DEFAULT 'Allegation',
                published_at TEXT,
                risk_level TEXT NOT NULL DEFAULT 'Moderate',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    """Convert a sqlite3.Row to a plain dictionary."""
    if row is None:
        return None
    return dict(row)


def rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    """Convert a list of sqlite3.Row objects to dictionaries."""
    return [dict(r) for r in rows]


def get_dashboard_stats(db_path: str = DATABASE_PATH) -> Dict[str, Any]:
    """Return aggregate metrics and Chart.js data for the main dashboard."""
    conn = get_connection(db_path)
    try:
        counts = {}
        for entity_type, key in [
            ("website", "total_websites"),
            ("account", "total_accounts"),
            ("article", "total_articles"),
            ("claim", "total_claims"),
        ]:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM entities WHERE entity_type = ?",
                (entity_type,),
            ).fetchone()
            counts[key] = row["cnt"] if row else 0

        claims_table_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM claims").fetchone()["cnt"]
        counts["total_claims"] = max(counts["total_claims"], claims_table_cnt)

        inv_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM investigations").fetchone()["cnt"]
        ev_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM evidence").fetchone()["cnt"]
        counts["total_investigations"] = inv_cnt
        counts["total_evidence"] = ev_cnt

        risk_rows = conn.execute(
            "SELECT risk_level, COUNT(*) AS cnt FROM investigations GROUP BY risk_level"
        ).fetchall()
        risk_distribution = {"Low": 0, "Moderate": 0, "Elevated": 0, "High": 0}
        for r in risk_rows:
            lvl = r["risk_level"]
            if lvl in risk_distribution:
                risk_distribution[lvl] = r["cnt"]

        avg_row = conn.execute("SELECT AVG(risk_score) AS avg_score FROM investigations").fetchone()
        avg_risk = round(avg_row["avg_score"] or 0.0, 1)

        recent = rows_to_dicts(
            conn.execute(
                """
                SELECT id, title, target_url, source_type, risk_score, risk_level, status, created_at
                FROM investigations
                ORDER BY created_at DESC, id DESC
                LIMIT 6
                """
            ).fetchall()
        )

        timeline_rows = rows_to_dicts(
            conn.execute(
                """
                SELECT substr(created_at, 1, 10) AS day,
                       COUNT(*) AS count,
                       ROUND(AVG(risk_score), 1) AS avg_risk
                FROM investigations
                GROUP BY substr(created_at, 1, 10)
                ORDER BY day ASC
                LIMIT 14
                """
            ).fetchall()
        )

        stance_rows = conn.execute(
            "SELECT stance, COUNT(*) AS cnt FROM evidence GROUP BY stance"
        ).fetchall()
        stance_breakdown = {"Supporting": 0, "Contradicting": 0, "Contextual": 0}
        for r in stance_rows:
            if r["stance"] in stance_breakdown:
                stance_breakdown[r["stance"]] = r["cnt"]

        return {
            "counts": counts,
            "avg_risk_score": avg_risk,
            "risk_distribution": risk_distribution,
            "recent_investigations": recent,
            "timeline": timeline_rows,
            "stance_breakdown": stance_breakdown,
        }
    finally:
        conn.close()


def search_investigations(
    query: str = "",
    source_type: str = "",
    risk_level: str = "",
    date_from: str = "",
    date_to: str = "",
    db_path: str = DATABASE_PATH,
) -> List[Dict[str, Any]]:
    """Search and filter investigations with entity/evidence counts."""
    conn = get_connection(db_path)
    try:
        sql = """
            SELECT i.*,
                   (SELECT COUNT(*) FROM entities e WHERE e.investigation_id = i.id) AS entity_count,
                   (SELECT COUNT(*) FROM claims c WHERE c.investigation_id = i.id) AS claim_count,
                   (SELECT COUNT(*) FROM evidence ev WHERE ev.investigation_id = i.id) AS evidence_count
            FROM investigations i
            WHERE 1=1
        """
        params: List[Any] = []

        if query:
            like = f"%{query.strip()}%"
            sql += """
                AND (
                    i.title LIKE ? OR i.summary LIKE ? OR i.target_url LIKE ?
                    OR EXISTS (SELECT 1 FROM entities e2 WHERE e2.investigation_id = i.id AND (e2.name LIKE ? OR e2.platform_or_domain LIKE ?))
                    OR EXISTS (SELECT 1 FROM claims c2 WHERE c2.investigation_id = i.id AND (c2.claim_text LIKE ? OR c2.keywords LIKE ?))
                )
            """
            params.extend([like, like, like, like, like, like, like])

        if source_type and source_type != "all":
            sql += " AND LOWER(i.source_type) = LOWER(?)"
            params.append(source_type)

        if risk_level and risk_level != "all":
            sql += " AND LOWER(i.risk_level) = LOWER(?)"
            params.append(risk_level)

        if date_from:
            sql += " AND substr(i.created_at, 1, 10) >= ?"
            params.append(date_from)

        if date_to:
            sql += " AND substr(i.created_at, 1, 10) <= ?"
            params.append(date_to)

        sql += " ORDER BY i.created_at DESC, i.id DESC"
        rows = rows_to_dicts(conn.execute(sql, params).fetchall())
        for row in rows:
            row["verified_facts"] = json.loads(row.get("verified_facts_json") or "[]")
            row["ai_assessment"] = json.loads(row.get("ai_assessment_json") or "{}")
        return rows
    finally:
        conn.close()


def get_investigation_detail(investigation_id: int, db_path: str = DATABASE_PATH) -> Optional[Dict[str, Any]]:
    """Fetch complete details, entities, relationships, claims, and evidence for an investigation."""
    conn = get_connection(db_path)
    try:
        inv = row_to_dict(
            conn.execute("SELECT * FROM investigations WHERE id = ?", (investigation_id,)).fetchone()
        )
        if not inv:
            return None

        inv["verified_facts"] = json.loads(inv.get("verified_facts_json") or "[]")
        inv["ai_assessment"] = json.loads(inv.get("ai_assessment_json") or "{}")

        entities = rows_to_dicts(
            conn.execute(
                "SELECT * FROM entities WHERE investigation_id = ? ORDER BY id ASC",
                (investigation_id,),
            ).fetchall()
        )
        for ent in entities:
            ent["metadata"] = json.loads(ent.get("metadata_json") or "{}")

        relationships = rows_to_dicts(
            conn.execute(
                """
                SELECT r.*,
                       se.name AS source_name, se.entity_type AS source_type,
                       te.name AS target_name, te.entity_type AS target_type
                FROM relationships r
                JOIN entities se ON r.source_entity_id = se.id
                JOIN entities te ON r.target_entity_id = te.id
                WHERE r.investigation_id = ?
                ORDER BY r.id ASC
                """,
                (investigation_id,),
            ).fetchall()
        )

        claims = rows_to_dicts(
            conn.execute(
                "SELECT * FROM claims WHERE investigation_id = ? ORDER BY similarity_score DESC, id ASC",
                (investigation_id,),
            ).fetchall()
        )

        evidence = rows_to_dicts(
            conn.execute(
                "SELECT * FROM evidence WHERE investigation_id = ? ORDER BY id ASC",
                (investigation_id,),
            ).fetchall()
        )

        return {
            "investigation": inv,
            "entities": entities,
            "relationships": relationships,
            "claims": claims,
            "evidence": evidence,
        }
    finally:
        conn.close()


def get_network_graph(
    investigation_id: Optional[int] = None,
    entity_type: str = "all",
    query: str = "",
    db_path: str = DATABASE_PATH,
) -> Dict[str, Any]:
    """Return D3.js-ready nodes and links filtered by investigation, node type, and search."""
    conn = get_connection(db_path)
    try:
        sql = """
            SELECT e.*, i.title AS investigation_title, i.risk_level AS investigation_risk_level
            FROM entities e
            JOIN investigations i ON e.investigation_id = i.id
            WHERE 1=1
        """
        params: List[Any] = []
        if investigation_id:
            sql += " AND e.investigation_id = ?"
            params.append(investigation_id)
        if entity_type and entity_type != "all":
            sql += " AND LOWER(e.entity_type) = LOWER(?)"
            params.append(entity_type)
        if query:
            like = f"%{query.strip()}%"
            sql += " AND (e.name LIKE ? OR e.platform_or_domain LIKE ? OR e.url LIKE ?)"
            params.extend([like, like, like])

        nodes = rows_to_dicts(conn.execute(sql, params).fetchall())
        node_ids = {n["id"] for n in nodes}

        for n in nodes:
            n["metadata"] = json.loads(n.get("metadata_json") or "{}")

        rel_sql = "SELECT * FROM relationships WHERE 1=1"
        rel_params: List[Any] = []
        if investigation_id:
            rel_sql += " AND investigation_id = ?"
            rel_params.append(investigation_id)

        all_links = rows_to_dicts(conn.execute(rel_sql, rel_params).fetchall())
        links = [
            {
                "id": link["id"],
                "source": link["source_entity_id"],
                "target": link["target_entity_id"],
                "relationship_type": link["relationship_type"],
                "strength": link["strength"],
                "description": link["description"],
                "investigation_id": link["investigation_id"],
            }
            for link in all_links
            if link["source_entity_id"] in node_ids and link["target_entity_id"] in node_ids
        ]

        return {"nodes": nodes, "links": links}
    finally:
        conn.close()


def search_evidence(
    query: str = "",
    source_type: str = "all",
    risk_level: str = "all",
    stance: str = "all",
    investigation_id: Optional[int] = None,
    date_from: str = "",
    date_to: str = "",
    db_path: str = DATABASE_PATH,
) -> List[Dict[str, Any]]:
    """Search and filter evidence entries across investigations."""
    conn = get_connection(db_path)
    try:
        sql = """
            SELECT ev.*, i.title AS investigation_title, c.claim_text AS linked_claim
            FROM evidence ev
            JOIN investigations i ON ev.investigation_id = i.id
            LEFT JOIN claims c ON ev.claim_id = c.id
            WHERE 1=1
        """
        params: List[Any] = []

        if investigation_id:
            sql += " AND ev.investigation_id = ?"
            params.append(investigation_id)
        if query:
            like = f"%{query.strip()}%"
            sql += " AND (ev.source_title LIKE ? OR ev.source_url LIKE ? OR ev.excerpt LIKE ? OR ev.notes LIKE ? OR c.claim_text LIKE ?)"
            params.extend([like, like, like, like, like])
        if source_type and source_type != "all":
            sql += " AND LOWER(ev.source_type) = LOWER(?)"
            params.append(source_type)
        if risk_level and risk_level != "all":
            sql += " AND LOWER(ev.risk_level) = LOWER(?)"
            params.append(risk_level)
        if stance and stance != "all":
            sql += " AND LOWER(ev.stance) = LOWER(?)"
            params.append(stance)
        if date_from:
            sql += " AND COALESCE(substr(ev.published_at, 1, 10), substr(ev.created_at, 1, 10)) >= ?"
            params.append(date_from)
        if date_to:
            sql += " AND COALESCE(substr(ev.published_at, 1, 10), substr(ev.created_at, 1, 10)) <= ?"
            params.append(date_to)

        sql += " ORDER BY ev.created_at DESC, ev.id DESC"
        return rows_to_dicts(conn.execute(sql, params).fetchall())
    finally:
        conn.close()


def search_all_records(
    query: str = "",
    source_type: str = "all",
    risk_level: str = "all",
    date_from: str = "",
    date_to: str = "",
    db_path: str = DATABASE_PATH,
) -> Dict[str, Any]:
    """Unified search across accounts, websites, articles, claims, and investigations."""
    conn = get_connection(db_path)
    try:
        ent_sql = """
            SELECT e.*, i.title AS investigation_title, i.risk_level AS investigation_risk_level
            FROM entities e
            JOIN investigations i ON e.investigation_id = i.id
            WHERE 1=1
        """
        params: List[Any] = []
        if query:
            like = f"%{query.strip()}%"
            ent_sql += " AND (e.name LIKE ? OR e.platform_or_domain LIKE ? OR e.url LIKE ?)"
            params.extend([like, like, like])
        if source_type and source_type != "all":
            ent_sql += " AND LOWER(e.entity_type) = LOWER(?)"
            params.append(source_type)
        if risk_level and risk_level != "all":
            ent_sql += " AND LOWER(i.risk_level) = LOWER(?)"
            params.append(risk_level)
        if date_from:
            ent_sql += " AND COALESCE(substr(e.published_at, 1, 10), substr(e.created_at, 1, 10)) >= ?"
            params.append(date_from)
        if date_to:
            ent_sql += " AND COALESCE(substr(e.published_at, 1, 10), substr(e.created_at, 1, 10)) <= ?"
            params.append(date_to)

        ent_sql += " ORDER BY e.risk_score DESC, e.id DESC LIMIT 100"
        entities = rows_to_dicts(conn.execute(ent_sql, params).fetchall())

        claims_sql = """
            SELECT c.*, i.title AS investigation_title, i.risk_level AS investigation_risk_level
            FROM claims c
            JOIN investigations i ON c.investigation_id = i.id
            WHERE 1=1
        """
        c_params: List[Any] = []
        if query:
            like = f"%{query.strip()}%"
            claims_sql += " AND (c.claim_text LIKE ? OR c.keywords LIKE ?)"
            c_params.extend([like, like])
        if risk_level and risk_level != "all":
            claims_sql += " AND LOWER(i.risk_level) = LOWER(?)"
            c_params.append(risk_level)
        if date_from:
            claims_sql += " AND substr(c.created_at, 1, 10) >= ?"
            c_params.append(date_from)
        if date_to:
            claims_sql += " AND substr(c.created_at, 1, 10) <= ?"
            c_params.append(date_to)
        claims_sql += " ORDER BY c.similarity_score DESC, c.id DESC LIMIT 100"
        claims = rows_to_dicts(conn.execute(claims_sql, c_params).fetchall())

        return {
            "entities": entities,
            "claims": claims,
            "investigations": search_investigations(query, source_type, risk_level, date_from, date_to, db_path),
        }
    finally:
        conn.close()
