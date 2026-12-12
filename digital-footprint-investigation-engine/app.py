import json
import re
from typing import Any, Dict, List
from urllib.parse import urlparse

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from backend.database import (
    get_connection,
    get_dashboard_stats,
    get_investigation_detail,
    get_network_graph,
    init_db,
    rows_to_dicts,
    search_all_records,
    search_evidence,
    search_investigations,
    utc_now_iso,
)
from backend.nlp_engine import analyze_document, detect_coordination_and_similarity
from backend.pdf_generator import generate_investigation_pdf
from backend.scraper import BUILTIN_PUBLIC_SAMPLES, build_manual_text_payload, fetch_public_url
from backend.seed_data import seed_database
from config import Config


def create_app(test_config: Dict[str, Any] = None) -> Flask:
    """Application factory for the Digital Footprint Investigation Engine."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db_path = app.config["DATABASE_PATH"]
    init_db(db_path)
    seed_database(db_path)

    @app.before_request
    def load_current_user() -> None:
        g.current_user = None
        user_id = session.get("user_id")
        if user_id:
            conn = get_connection(db_path)
            try:
                row = conn.execute(
                    "SELECT id, username, email, role, created_at FROM users WHERE id = ?",
                    (user_id,),
                ).fetchone()
                if row:
                    g.current_user = dict(row)
                else:
                    session.pop("user_id", None)
            finally:
                conn.close()

    @app.context_processor
    def inject_globals() -> Dict[str, Any]:
        return {
            "app_name": app.config["APP_NAME"],
            "current_user": g.current_user,
        }

    # ------------------------------------------------------------------
    # HTML Page Routes (9 Required Pages)
    # ------------------------------------------------------------------

    @app.route("/health")
    def health_page():
        return jsonify({"status": "ok", "service": "DFIE", "version": "2.0"})

    @app.route("/robots.txt")
    def robots_page():
        return "User-agent: *\nDisallow: /api/\n", 200, {"Content-Type": "text/plain; charset=utf-8"}

    @app.route("/")
    def home_page():
        stats = get_dashboard_stats(db_path)
        return render_template("index.html", stats=stats)

    @app.route("/auth")
    @app.route("/login")
    @app.route("/register")
    def auth_page():
        mode = "register" if request.path == "/register" else "login"
        return render_template("auth.html", mode=mode)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("home_page"))

    @app.route("/dashboard")
    def dashboard_page():
        stats = get_dashboard_stats(db_path)
        return render_template("dashboard.html", stats=stats)

    @app.route("/analyze")
    def analyze_page():
        samples = [
            {"url": url, "title": data["title"], "domain": data["domain"]}
            for url, data in BUILTIN_PUBLIC_SAMPLES.items()
        ]
        return render_template("analyze.html", samples=samples)

    @app.route("/network")
    def network_page():
        investigations = search_investigations(db_path=db_path)
        selected_inv = request.args.get("investigation_id", type=int)
        return render_template(
            "network.html",
            investigations=investigations,
            selected_investigation_id=selected_inv,
        )

    @app.route("/detection")
    def detection_page():
        investigations = search_investigations(db_path=db_path)
        return render_template("detection.html", investigations=investigations)

    @app.route("/evidence")
    def evidence_page():
        investigations = search_investigations(db_path=db_path)
        selected_inv = request.args.get("investigation_id", type=int)
        return render_template(
            "evidence.html",
            investigations=investigations,
            selected_investigation_id=selected_inv,
        )

    @app.route("/history")
    def history_page():
        return render_template("history.html")

    @app.route("/reports")
    def reports_page():
        investigations = search_investigations(db_path=db_path)
        selected_inv = request.args.get("investigation_id", type=int)
        if not selected_inv and investigations:
            selected_inv = investigations[0]["id"]
        detail = get_investigation_detail(selected_inv, db_path) if selected_inv else None
        return render_template(
            "reports.html",
            investigations=investigations,
            detail=detail,
            selected_investigation_id=selected_inv,
        )

    # ------------------------------------------------------------------
    # Authentication API
    # ------------------------------------------------------------------

    @app.route("/api/auth/register", methods=["POST"])
    def api_register():
        data = request.get_json(silent=True) or request.form
        username = (data.get("username") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        role = (data.get("role") or "OSINT Analyst").strip()[:40]

        if len(username) < 3 or not re.match(r"^[A-Za-z0-9_.-]+$", username):
            return jsonify({"error": "Username must be at least 3 characters (letters, numbers, _, ., -)."}), 400
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            return jsonify({"error": "Please enter a valid email address."}), 400
        if len(password) < 8:
            return jsonify({"error": "Password must be at least 8 characters long."}), 400

        conn = get_connection(db_path)
        try:
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ? OR email = ?",
                (username, email),
            ).fetchone()
            if existing:
                return jsonify({"error": "An account with this username or email already exists."}), 409

            cur = conn.execute(
                """
                INSERT INTO users (username, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, email, generate_password_hash(password), role, utc_now_iso()),
            )
            conn.commit()
            session.clear()
            session["user_id"] = cur.lastrowid
            return jsonify(
                {
                    "message": "Registration successful.",
                    "user": {"id": cur.lastrowid, "username": username, "email": email, "role": role},
                }
            ), 201
        finally:
            conn.close()

    @app.route("/api/auth/login", methods=["POST"])
    def api_login():
        data = request.get_json(silent=True) or request.form
        identifier = (data.get("identifier") or data.get("email") or "").strip()
        password = data.get("password") or ""

        if not identifier or not password:
            return jsonify({"error": "Email/username and password are required."}), 400

        conn = get_connection(db_path)
        try:
            user = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?) OR username = ?",
                (identifier, identifier),
            ).fetchone()
            if not user or not check_password_hash(user["password_hash"], password):
                return jsonify({"error": "Invalid credentials. Please check your username/email and password."}), 401

            session.clear()
            session["user_id"] = user["id"]
            return jsonify(
                {
                    "message": "Signed in successfully.",
                    "user": {
                        "id": user["id"],
                        "username": user["username"],
                        "email": user["email"],
                        "role": user["role"],
                    },
                }
            )
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Dashboard & Search APIs
    # ------------------------------------------------------------------

    @app.route("/api/dashboard", methods=["GET"])
    def api_dashboard():
        return jsonify(get_dashboard_stats(db_path))

    @app.route("/api/search", methods=["GET"])
    def api_search():
        q = request.args.get("q", "")
        source_type = request.args.get("source_type", "all")
        risk_level = request.args.get("risk_level", "all")
        date_from = request.args.get("date_from", "")
        date_to = request.args.get("date_to", "")
        return jsonify(search_all_records(q, source_type, risk_level, date_from, date_to, db_path))

    @app.route("/api/history", methods=["GET"])
    def api_history():
        q = request.args.get("q", "")
        source_type = request.args.get("source_type", "all")
        risk_level = request.args.get("risk_level", "all")
        date_from = request.args.get("date_from", "")
        date_to = request.args.get("date_to", "")
        items = search_investigations(q, source_type, risk_level, date_from, date_to, db_path)
        return jsonify({"investigations": items, "count": len(items)})

    @app.route("/api/investigations/<int:inv_id>", methods=["GET"])
    def api_investigation_detail(inv_id: int):
        detail = get_investigation_detail(inv_id, db_path)
        if not detail:
            return jsonify({"error": "Investigation not found."}), 404
        return jsonify(detail)

    # ------------------------------------------------------------------
    # Digital Footprint Analysis API
    # ------------------------------------------------------------------

    @app.route("/api/analyze", methods=["POST"])
    def api_analyze():
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "Request body must be a JSON object."}), 400
        mode = (data.get("mode") or "url").strip().lower()
        if mode not in {"url", "text"}:
            return jsonify({"error": "Analysis mode must be 'url' or 'text'."}), 400
        url = (data.get("url") or "").strip()
        manual_text = (data.get("text") or "").strip()
        manual_title = (data.get("title") or "").strip()
        published_at = (data.get("published_at") or "").strip()

        try:
            if mode == "text":
                doc = build_manual_text_payload(url, manual_title, manual_text, published_at)
            else:
                if not url:
                    return jsonify({"error": "Please enter a public website or article URL."}), 400
                doc = fetch_public_url(url)
        except PermissionError as exc:
            return jsonify({"error": str(exc)}), 403
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except ConnectionError as exc:
            return jsonify({"error": str(exc)}), 502

        # Gather corpus for TF-IDF similarity matching
        conn = get_connection(db_path)
        try:
            corpus_rows = conn.execute(
                """
                SELECT c.investigation_id, i.title, c.claim_text AS text
                FROM claims c
                JOIN investigations i ON c.investigation_id = i.id
                """
            ).fetchall()
            corpus = rows_to_dicts(corpus_rows)
        finally:
            conn.close()

        analysis = analyze_document(doc, corpus_texts=corpus)

        # Persist investigation, entities, relationships, claims, and initial evidence to SQLite
        now_ts = utc_now_iso()
        parsed = urlparse(doc["url"])
        source_type = "article" if parsed.path and parsed.path not in {"", "/"} else "website"
        ai_payload = {
            "risk_score": analysis["risk_score"],
            "risk_level": analysis["risk_level"],
            "signals": analysis["signals"],
            "keywords": analysis["keywords"],
            "similarity_matches": analysis["similarity_matches"],
            "disclaimer": analysis["epistemic_notice"],
        }

        conn = get_connection(db_path)
        try:
            inv_cur = conn.execute(
                """
                INSERT INTO investigations (
                    title, target_url, source_type, summary, risk_score, risk_level,
                    status, created_by, created_at, verified_facts_json, ai_assessment_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc["title"],
                    doc["url"],
                    source_type,
                    (doc.get("meta_description") or doc["text"][:260]).strip(),
                    analysis["risk_score"],
                    analysis["risk_level"],
                    "Completed",
                    session.get("user_id"),
                    now_ts,
                    json.dumps(analysis["verified_facts"]),
                    json.dumps(ai_payload),
                ),
            )
            inv_id = inv_cur.lastrowid

            # Website node
            web_cur = conn.execute(
                """
                INSERT INTO entities (
                    investigation_id, entity_type, name, url, platform_or_domain,
                    published_at, risk_score, metadata_json, created_at
                ) VALUES (?, 'website', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inv_id,
                    doc["domain"],
                    f"{parsed.scheme}://{doc['domain']}",
                    doc["domain"],
                    doc["published_at"],
                    round(analysis["risk_score"] * 0.9, 1),
                    json.dumps({"fetch_mode": doc["fetch_mode"]}),
                    now_ts,
                ),
            )
            web_id = web_cur.lastrowid

            # Article node
            art_cur = conn.execute(
                """
                INSERT INTO entities (
                    investigation_id, entity_type, name, url, platform_or_domain,
                    published_at, risk_score, metadata_json, created_at
                ) VALUES (?, 'article', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inv_id,
                    doc["title"],
                    doc["url"],
                    doc["domain"],
                    doc["published_at"],
                    analysis["risk_score"],
                    json.dumps({"word_count": doc["word_count"], "author": doc["author"]}),
                    now_ts,
                ),
            )
            art_id = art_cur.lastrowid

            conn.execute(
                """
                INSERT INTO relationships (
                    investigation_id, source_entity_id, target_entity_id,
                    relationship_type, strength, description, created_at
                ) VALUES (?, ?, ?, 'PUBLISHED_ON', 0.95, ?, ?)
                """,
                (inv_id, art_id, web_id, f"Public content hosted on {doc['domain']}", now_ts),
            )

            # Outbound linked domains
            for ext_dom in doc.get("outbound_domains", [])[:6]:
                ext_cur = conn.execute(
                    """
                    INSERT INTO entities (
                        investigation_id, entity_type, name, url, platform_or_domain,
                        published_at, risk_score, metadata_json, created_at
                    ) VALUES (?, 'website', ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        ext_dom,
                        f"https://{ext_dom}",
                        ext_dom,
                        doc["published_at"],
                        round(analysis["risk_score"] * 0.5, 1),
                        json.dumps({"role": "outbound_reference"}),
                        now_ts,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO relationships (
                        investigation_id, source_entity_id, target_entity_id,
                        relationship_type, strength, description, created_at
                    ) VALUES (?, ?, ?, 'LINKS_TO', 0.72, ?, ?)
                    """,
                    (inv_id, art_id, ext_cur.lastrowid, f"Article links externally to {ext_dom}", now_ts),
                )

            # Mentioned public social accounts
            for handle in doc.get("mentioned_accounts", [])[:6]:
                acc_cur = conn.execute(
                    """
                    INSERT INTO entities (
                        investigation_id, entity_type, name, url, platform_or_domain,
                        published_at, risk_score, metadata_json, created_at
                    ) VALUES (?, 'account', ?, ?, 'public-social-mention', ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        handle,
                        doc["url"],
                        doc["published_at"],
                        round(analysis["risk_score"] * 0.75, 1),
                        json.dumps({"mentioned_in": doc["domain"]}),
                        now_ts,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO relationships (
                        investigation_id, source_entity_id, target_entity_id,
                        relationship_type, strength, description, created_at
                    ) VALUES (?, ?, ?, 'MENTIONED_WITH', 0.78, ?, ?)
                    """,
                    (inv_id, acc_cur.lastrowid, art_id, f"Public handle {handle} referenced in analyzed text", now_ts),
                )

            # Extracted claims + initial evidence
            top_sim = analysis["similarity_matches"][0]["similarity"] if analysis["similarity_matches"] else 0.0
            kw_str = ", ".join(analysis["keywords"][:6])
            first_claim_id = None
            for idx, clm in enumerate(analysis["extracted_claims"]):
                clm_ent_cur = conn.execute(
                    """
                    INSERT INTO entities (
                        investigation_id, entity_type, name, url, platform_or_domain,
                        published_at, risk_score, metadata_json, created_at
                    ) VALUES (?, 'claim', ?, ?, 'Extracted Claim', ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        clm["claim_text"][:140],
                        doc["url"],
                        doc["published_at"],
                        analysis["risk_score"],
                        json.dumps({"epistemic_status": clm["epistemic_status"]}),
                        now_ts,
                    ),
                )
                clm_cur = conn.execute(
                    """
                    INSERT INTO claims (
                        investigation_id, entity_id, claim_text, keywords,
                        epistemic_status, similarity_score, cluster_label, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        clm_ent_cur.lastrowid,
                        clm["claim_text"],
                        kw_str,
                        clm["epistemic_status"],
                        top_sim,
                        f"Case-{inv_id}-Claim-{idx+1}",
                        now_ts,
                    ),
                )
                if first_claim_id is None:
                    first_claim_id = clm_cur.lastrowid

                conn.execute(
                    """
                    INSERT INTO relationships (
                        investigation_id, source_entity_id, target_entity_id,
                        relationship_type, strength, description, created_at
                    ) VALUES (?, ?, ?, 'MAKES_CLAIM', 0.90, ?, ?)
                    """,
                    (inv_id, art_id, clm_ent_cur.lastrowid, "Claim extracted from public page text", now_ts),
                )

            conn.execute(
                """
                INSERT INTO evidence (
                    investigation_id, claim_id, source_url, source_title, source_type,
                    excerpt, stance, epistemic_category, published_at, risk_level, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'Contextual', 'Allegation', ?, ?, ?, ?)
                """,
                (
                    inv_id,
                    first_claim_id,
                    doc["url"],
                    doc["title"],
                    source_type,
                    doc["text"][:450],
                    doc["published_at"],
                    analysis["risk_level"],
                    f"Initial public snapshot captured via {doc['fetch_mode']}. Keywords: {kw_str}",
                    now_ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        return jsonify(
            {
                "investigation_id": inv_id,
                "document": doc,
                "analysis": analysis,
            }
        ), 201

    # ------------------------------------------------------------------
    # Network Relationship Graph API
    # ------------------------------------------------------------------

    @app.route("/api/network", methods=["GET"])
    def api_network():
        inv_id = request.args.get("investigation_id", type=int)
        entity_type = request.args.get("entity_type", "all")
        q = request.args.get("q", "")
        return jsonify(get_network_graph(inv_id, entity_type, q, db_path))

    # ------------------------------------------------------------------
    # Misinformation Detection API
    # ------------------------------------------------------------------

    @app.route("/api/detection", methods=["GET"])
    def api_detection_overview():
        inv_id = request.args.get("investigation_id", type=int)
        conn = get_connection(db_path)
        try:
            sql = """
                SELECT c.id, c.investigation_id, i.title AS investigation_title, i.risk_score,
                       i.risk_level, c.claim_text, c.keywords, c.epistemic_status,
                       c.similarity_score, c.cluster_label, c.created_at,
                       e.name AS entity_name, e.published_at
                FROM claims c
                JOIN investigations i ON c.investigation_id = i.id
                LEFT JOIN entities e ON c.entity_id = e.id
                WHERE 1=1
            """
            params: List[Any] = []
            if inv_id:
                sql += " AND c.investigation_id = ?"
                params.append(inv_id)
            sql += " ORDER BY c.similarity_score DESC, i.risk_score DESC"
            claims = rows_to_dicts(conn.execute(sql, params).fetchall())

            # Build items from entities + evidence for coordination/similarity matrix
            ev_sql = """
                SELECT ev.id, ev.source_title AS label, ev.source_url, ev.source_type AS account,
                       ev.excerpt AS text, COALESCE(ev.published_at, ev.created_at) AS timestamp,
                       ev.investigation_id
                FROM evidence ev
                WHERE 1=1
            """
            ev_params: List[Any] = []
            if inv_id:
                ev_sql += " AND ev.investigation_id = ?"
                ev_params.append(inv_id)
            ev_items = rows_to_dicts(conn.execute(ev_sql, ev_params).fetchall())

            detection_res = detect_coordination_and_similarity(ev_items)
            return jsonify({"claims": claims, "detection": detection_res})
        finally:
            conn.close()

    @app.route("/api/detection/run", methods=["POST"])
    def api_detection_custom():
        data = request.get_json(silent=True) or {}
        items = data.get("items") or []
        if not isinstance(items, list) or len(items) < 2:
            return jsonify({"error": "Please provide at least 2 public text entries with optional timestamps to compare."}), 400
        result = detect_coordination_and_similarity(items)
        return jsonify(result)

    # ------------------------------------------------------------------
    # Evidence Management API
    # ------------------------------------------------------------------

    @app.route("/api/evidence", methods=["GET", "POST"])
    def api_evidence():
        if request.method == "GET":
            q = request.args.get("q", "")
            source_type = request.args.get("source_type", "all")
            risk_level = request.args.get("risk_level", "all")
            stance = request.args.get("stance", "all")
            inv_id = request.args.get("investigation_id", type=int)
            date_from = request.args.get("date_from", "")
            date_to = request.args.get("date_to", "")
            items = search_evidence(q, source_type, risk_level, stance, inv_id, date_from, date_to, db_path)
            return jsonify({"evidence": items, "count": len(items)})

        data = request.get_json(silent=True) or {}
        inv_id = data.get("investigation_id")
        source_url = (data.get("source_url") or "").strip()
        source_title = (data.get("source_title") or "").strip()
        source_type = (data.get("source_type") or "article").strip()
        excerpt = (data.get("excerpt") or "").strip()
        stance = (data.get("stance") or "Contextual").strip()
        epistemic_category = (data.get("epistemic_category") or "Allegation").strip()
        published_at = (data.get("published_at") or "").strip()
        risk_level = (data.get("risk_level") or "Moderate").strip()
        notes = (data.get("notes") or "").strip()

        if not inv_id or not source_url or not source_title or len(excerpt) < 15:
            return jsonify(
                {"error": "Investigation, source title, source URL, and an excerpt (>= 15 chars) are required."}
            ), 400
        parsed = urlparse(source_url)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return jsonify({"error": "Evidence source URL must be a valid public http:// or https:// URL without embedded credentials."}), 400

        conn = get_connection(db_path)
        try:
            inv_exists = conn.execute("SELECT id FROM investigations WHERE id = ?", (inv_id,)).fetchone()
            if not inv_exists:
                return jsonify({"error": "Referenced investigation not found."}), 404

            cur = conn.execute(
                """
                INSERT INTO evidence (
                    investigation_id, source_url, source_title, source_type,
                    excerpt, stance, epistemic_category, published_at, risk_level, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inv_id,
                    source_url,
                    source_title,
                    source_type,
                    excerpt,
                    stance,
                    epistemic_category,
                    published_at or None,
                    risk_level,
                    notes,
                    utc_now_iso(),
                ),
            )
            conn.commit()
            return jsonify({"message": "Evidence added successfully.", "id": cur.lastrowid}), 201
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # PDF Report Download
    # ------------------------------------------------------------------

    @app.route("/api/reports/<int:inv_id>/pdf", methods=["GET"])
    def api_download_pdf(inv_id: int):
        detail = get_investigation_detail(inv_id, db_path)
        if not detail:
            return jsonify({"error": "Investigation not found."}), 404

        pdf_stream = generate_investigation_pdf(detail)
        safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", detail["investigation"]["title"].lower()).strip("-")[:45]
        filename = f"dfie-report-{inv_id}-{safe_slug or 'case'}.pdf"
        return send_file(
            pdf_stream,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename,
        )

    # ------------------------------------------------------------------
    # Error Handlers
    # ------------------------------------------------------------------

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "API endpoint or resource not found."}), 404
        return render_template("index.html", stats=get_dashboard_stats(db_path), error_message="Requested page was not found."), 404

    @app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error occurred."}), 500
        return render_template("index.html", stats=get_dashboard_stats(db_path), error_message="An unexpected error occurred."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(__import__("os").environ.get("PORT", "5000")), debug=False)
