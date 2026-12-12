import json
import os
from werkzeug.security import generate_password_hash

from backend.database import get_connection
from config import DATABASE_PATH


def seed_database(db_path: str = DATABASE_PATH) -> None:
    """Populate initial demo user and sample OSINT investigations if database is empty."""
    conn = get_connection(db_path)
    try:
        user_count = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        # Public deployments must not ship a known default password. Enable the
        # convenience demo analyst only for local demonstrations explicitly.
        if user_count == 0 and os.environ.get("DFIE_ENABLE_DEMO_LOGIN", "false").lower() == "true":
            conn.execute(
                """
                INSERT INTO users (username, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "analyst_demo",
                    "analyst@dfie.local",
                    generate_password_hash(os.environ.get("DFIE_DEMO_PASSWORD", "ChangeThisDemoPassword!")),
                    "Lead OSINT Analyst",
                    "2026-12-01 09:00:00",
                ),
            )

        inv_count = conn.execute("SELECT COUNT(*) AS cnt FROM investigations").fetchone()["cnt"]
        if inv_count > 0:
            conn.commit()
            return

        demo_user = conn.execute("SELECT id FROM users LIMIT 1").fetchone()
        demo_user_id = demo_user["id"] if demo_user else None

        cases = [
            {
                "title": "Coordinated Municipal Water Advisory Claims",
                "target_url": "https://civicpulse-report.example/alerts/metro-water-notice",
                "source_type": "article",
                "summary": (
                    "Analysis of multiple newly observed public blog posts and social feeds sharing near-identical "
                    "unverified municipal water contamination alerts within a 14-minute publication window. "
                    "Contradicted by public utility laboratory telemetry."
                ),
                "risk_score": 78.4,
                "risk_level": "High",
                "created_at": "2026-12-08 14:22:00",
                "verified_facts": [
                    "Three public pages published near-verbatim advisory text between 2026-12-08 13:50 UTC and 14:04 UTC.",
                    "Public municipal water authority portal published routine turbidity compliance report at 2026-12-08 12:00 UTC.",
                    "Target domain civicpulse-report.example lacks public editorial masthead or verifiable laboratory citation.",
                ],
                "ai_assessment": {
                    "risk_score": 78.4,
                    "risk_level": "High",
                    "signals": [
                        {"factor": "Cross-Source Text Similarity", "score": 88, "detail": "88% TF-IDF cosine overlap across 3 articles and 2 social posts."},
                        {"factor": "Temporal Burst Window", "score": 82, "detail": "5 public posts clustered inside a 14-minute interval."},
                        {"factor": "Sensational & Urgent Framing", "score": 74, "detail": "High frequency of imperative urgency cues ('share immediately', 'cover-up')."},
                        {"factor": "Source Attribution Deficit", "score": 69, "detail": "Zero primary laboratory IDs or named regulatory filings cited."},
                    ],
                    "disclaimer": (
                        "AI-generated risk indicators reflect linguistic, similarity, and timing patterns only. "
                        "They do not constitute proof of intent or malice and require human verification."
                    ),
                },
                "entities": [
                    {"key": "web1", "type": "website", "name": "civicpulse-report.example", "url": "https://civicpulse-report.example", "domain": "civicpulse-report.example", "published_at": "2026-12-08 13:50:00", "risk_score": 76.0, "meta": {"whois_age_days": 19, "https": True}},
                    {"key": "web2", "type": "website", "name": "dailybrief-wire.example", "url": "https://dailybrief-wire.example", "domain": "dailybrief-wire.example", "published_at": "2026-12-08 13:57:00", "risk_score": 72.0, "meta": {"whois_age_days": 24, "https": True}},
                    {"key": "art1", "type": "article", "name": "Urgent Metro Water Alert: Unlisted Chemical Spike", "url": "https://civicpulse-report.example/alerts/metro-water-notice", "domain": "civicpulse-report.example", "published_at": "2026-12-08 13:50:00", "risk_score": 79.0, "meta": {"word_count": 412}},
                    {"key": "art2", "type": "article", "name": "Metro Residents Warned Over Unverified Water Report", "url": "https://dailybrief-wire.example/metro-water-warning", "domain": "dailybrief-wire.example", "published_at": "2026-12-08 13:57:00", "risk_score": 74.0, "meta": {"word_count": 388}},
                    {"key": "acc1", "type": "account", "name": "@metro_watch_feed", "url": "https://social.example/@metro_watch_feed", "domain": "social.example", "published_at": "2026-12-08 13:52:00", "risk_score": 71.0, "meta": {"public_handle": True, "posting_burst": "14m"}},
                    {"key": "acc2", "type": "account", "name": "@civic_alerts_now", "url": "https://social.example/@civic_alerts_now", "domain": "social.example", "published_at": "2026-12-08 14:04:00", "risk_score": 68.0, "meta": {"public_handle": True, "posting_burst": "14m"}},
                    {"key": "clm1", "type": "claim", "name": "Municipal Zone 4 tap water contains undisclosed industrial solvents", "url": "https://civicpulse-report.example/alerts/metro-water-notice", "domain": "Claim Cluster A", "published_at": "2026-12-08 13:50:00", "risk_score": 81.0, "meta": {"cluster": "Water-Advisory-A"}},
                ],
                "relationships": [
                    ("art1", "web1", "PUBLISHED_ON", 0.95, "Article hosted on primary blog domain"),
                    ("art2", "web2", "PUBLISHED_ON", 0.95, "Near-duplicate article hosted on secondary domain"),
                    ("acc1", "art1", "SHARED_BY", 0.88, "Shared within 2 minutes of article timestamp"),
                    ("acc2", "art2", "SHARED_BY", 0.86, "Shared within 7 minutes of secondary article"),
                    ("art1", "art2", "SIMILAR_CLAIM", 0.89, "88% TF-IDF lexical similarity across claim paragraphs"),
                    ("art1", "clm1", "MAKES_CLAIM", 0.92, "Primary assertion extracted from headline and lead"),
                    ("art2", "clm1", "MAKES_CLAIM", 0.90, "Repeats identical assertion without independent attribution"),
                    ("acc1", "acc2", "COORDINATED_WINDOW", 0.80, "Posted identical claim hashtags inside 14-minute window"),
                ],
                "claims": [
                    {
                        "entity_key": "clm1",
                        "text": "Municipal Zone 4 tap water contains undisclosed industrial solvents requiring immediate boil notice.",
                        "keywords": "municipal water, industrial solvents, boil notice, zone 4",
                        "epistemic_status": "Allegation / Contradicted by Official Public Record",
                        "similarity_score": 0.88,
                        "cluster_label": "Water-Advisory-A",
                    }
                ],
                "evidence": [
                    {
                        "source_url": "https://civicpulse-report.example/alerts/metro-water-notice",
                        "source_title": "CivicPulse Report — Urgent Metro Water Alert",
                        "source_type": "article",
                        "excerpt": "Unconfirmed sources indicate Zone 4 reservoirs detected elevated industrial solvents; share this warning before officials delete it.",
                        "stance": "Supporting",
                        "epistemic_category": "Allegation",
                        "published_at": "2026-12-08 13:50:00",
                        "risk_level": "High",
                        "notes": "Claim asserted anonymously; urgent sharing imperative detected.",
                    },
                    {
                        "source_url": "https://metro-water-utility.gov.example/reports/2026-12-08-compliance",
                        "source_title": "Metro Water Utility — Daily Quality Compliance Ledger",
                        "source_type": "public_record",
                        "excerpt": "All 18 municipal treatment sensors including Zone 4 recorded 0.00 mg/L volatile organic compounds on 2026-12-08 at 12:00 UTC. No boil advisory is active.",
                        "stance": "Contradicting",
                        "epistemic_category": "Verified Fact",
                        "published_at": "2026-12-08 12:00:00",
                        "risk_level": "Low",
                        "notes": "Official public telemetry contradicts contamination claim.",
                    },
                    {
                        "source_url": "https://dailybrief-wire.example/metro-water-warning",
                        "source_title": "DailyBrief Wire — Metro Residents Warned",
                        "source_type": "website",
                        "excerpt": "Residents in Zone 4 are advised by online reports to avoid tap water immediately due to suspected industrial solvent readings.",
                        "stance": "Supporting",
                        "epistemic_category": "Allegation",
                        "published_at": "2026-12-08 13:57:00",
                        "risk_level": "High",
                        "notes": "Rephrases CivicPulse Report verbatim without new primary evidence.",
                    },
                ],
            },
            {
                "title": "Regional Power Grid Outage Rumor Cluster",
                "target_url": "https://gridstatus-alert.example/blackout-schedule-leak",
                "source_type": "website",
                "summary": (
                    "Public social accounts and aggregator sites circulating claims of an unannounced 72-hour regional "
                    "rolling blackout using out-of-context 2023 substation photographs."
                ),
                "risk_score": 64.5,
                "risk_level": "Elevated",
                "created_at": "2026-12-09 10:15:00",
                "verified_facts": [
                    "Embedded substation photograph matches archived 2023 storm outage media.",
                    "Regional grid operator public status feed reports 99.8% normal load reserve on 2026-12-09.",
                ],
                "ai_assessment": {
                    "risk_score": 64.5,
                    "risk_level": "Elevated",
                    "signals": [
                        {"factor": "Recycled Claim Template", "score": 76, "detail": "Text mirrors recurring blackout rumor templates across 2 domains."},
                        {"factor": "Temporal Clustering", "score": 61, "detail": "Posts clustered within a 42-minute morning window."},
                        {"factor": "Emotional Urgency Language", "score": 66, "detail": "Uses alarmist framing ('secret 72-hour blackout leaked')."},
                        {"factor": "Corroboration Gap", "score": 55, "detail": "No verifiable operator bulletin linked."},
                    ],
                    "disclaimer": (
                        "Elevated risk score indicates pattern anomalies requiring human analyst review, not verified deception."
                    ),
                },
                "entities": [
                    {"key": "web1", "type": "website", "name": "gridstatus-alert.example", "url": "https://gridstatus-alert.example", "domain": "gridstatus-alert.example", "published_at": "2026-12-09 09:30:00", "risk_score": 65.0, "meta": {"https": True}},
                    {"key": "art1", "type": "article", "name": "Leaked 72-Hour Rolling Blackout Schedule Circulating Online", "url": "https://gridstatus-alert.example/blackout-schedule-leak", "domain": "gridstatus-alert.example", "published_at": "2026-12-09 09:30:00", "risk_score": 66.0, "meta": {"word_count": 340}},
                    {"key": "acc1", "type": "account", "name": "@powergrid_rumors", "url": "https://social.example/@powergrid_rumors", "domain": "social.example", "published_at": "2026-12-09 09:41:00", "risk_score": 62.0, "meta": {"public_handle": True}},
                    {"key": "acc2", "type": "account", "name": "@eastside_scanner", "url": "https://social.example/@eastside_scanner", "domain": "social.example", "published_at": "2026-12-09 10:05:00", "risk_score": 58.0, "meta": {"public_handle": True}},
                    {"key": "clm1", "type": "claim", "name": "Grid operator plans unannounced 72-hour rolling blackouts this weekend", "url": "https://gridstatus-alert.example/blackout-schedule-leak", "domain": "Claim Cluster B", "published_at": "2026-12-09 09:30:00", "risk_score": 64.0, "meta": {"cluster": "Grid-Outage-B"}},
                ],
                "relationships": [
                    ("art1", "web1", "PUBLISHED_ON", 0.94, "Published on gridstatus-alert.example"),
                    ("acc1", "art1", "SHARED_BY", 0.81, "Amplified article with urgent caption"),
                    ("acc2", "art1", "SHARED_BY", 0.72, "Reposted claim image 35 minutes later"),
                    ("art1", "clm1", "MAKES_CLAIM", 0.90, "Core blackout allegation"),
                    ("acc1", "acc2", "COORDINATED_WINDOW", 0.68, "Shared identical media hash within 24 minutes"),
                ],
                "claims": [
                    {
                        "entity_key": "clm1",
                        "text": "Regional grid operator has scheduled unannounced 72-hour rolling blackouts across residential zones.",
                        "keywords": "power grid, rolling blackout, leaked schedule, outage",
                        "epistemic_status": "Allegation / Unverified Claim",
                        "similarity_score": 0.76,
                        "cluster_label": "Grid-Outage-B",
                    }
                ],
                "evidence": [
                    {
                        "source_url": "https://gridstatus-alert.example/blackout-schedule-leak",
                        "source_title": "GridStatus Alert — Leaked 72-Hour Blackout",
                        "source_type": "article",
                        "excerpt": "An internal memo allegedly confirms rotating 72-hour power cuts starting Friday night.",
                        "stance": "Supporting",
                        "epistemic_category": "Allegation",
                        "published_at": "2026-12-09 09:30:00",
                        "risk_level": "Elevated",
                        "notes": "Relies on unverified screenshot without document metadata.",
                    },
                    {
                        "source_url": "https://iso-grid.org.example/live-capacity",
                        "source_title": "Regional ISO — Public Capacity Dashboard",
                        "source_type": "public_record",
                        "excerpt": "Reserve generation margin remains 18.4% above peak forecast through Sunday; no load-shedding events scheduled.",
                        "stance": "Contradicting",
                        "epistemic_category": "Verified Fact",
                        "published_at": "2026-12-09 08:45:00",
                        "risk_level": "Low",
                        "notes": "Official grid capacity report shows normal reserves.",
                    },
                ],
            },
            {
                "title": "Consumer Energy Rebate Misleading Policy Network",
                "target_url": "https://rebate-desk-news.example/emergency-utility-credit",
                "source_type": "website",
                "summary": (
                    "Cluster of ad-heavy domains publishing urgent claims about a 'mandatory 48-hour claim deadline' "
                    "for retroactive energy rebates, cross-linking to affiliate lead-capture pages."
                ),
                "risk_score": 82.0,
                "risk_level": "High",
                "created_at": "2026-12-10 16:40:00",
                "verified_facts": [
                    "Three interconnected domains share identical outbound affiliate redirect parameters.",
                    "Public energy commission press release states official rebate applications remain open until March 2027.",
                ],
                "ai_assessment": {
                    "risk_score": 82.0,
                    "risk_level": "High",
                    "signals": [
                        {"factor": "Cross-Domain Redirect Ring", "score": 89, "detail": "Outbound links from 2 articles route to the same lead-capture domain."},
                        {"factor": "Artificial Deadline Pressure", "score": 85, "detail": "Strong urgency keywords ('expires tonight', 'mandatory 48-hour window')."},
                        {"factor": "Textual Duplication", "score": 80, "detail": "81% similarity across rebate policy paragraphs."},
                        {"factor": "Institutional Fact Conflict", "score": 74, "detail": "Contradicts published utility commission timeline."},
                    ],
                    "disclaimer": (
                        "Automated similarity and link-graph findings are investigative leads and must be verified before action."
                    ),
                },
                "entities": [
                    {"key": "web1", "type": "website", "name": "rebate-desk-news.example", "url": "https://rebate-desk-news.example", "domain": "rebate-desk-news.example", "published_at": "2026-12-10 15:10:00", "risk_score": 83.0, "meta": {"https": True}},
                    {"key": "web2", "type": "website", "name": "utility-credit-portal.example", "url": "https://utility-credit-portal.example", "domain": "utility-credit-portal.example", "published_at": "2026-12-10 15:18:00", "risk_score": 85.0, "meta": {"https": True}},
                    {"key": "art1", "type": "article", "name": "Emergency Utility Credit Expires Tonight: Check Eligibility", "url": "https://rebate-desk-news.example/emergency-utility-credit", "domain": "rebate-desk-news.example", "published_at": "2026-12-10 15:10:00", "risk_score": 82.0, "meta": {"word_count": 510}},
                    {"key": "acc1", "type": "account", "name": "@savings_policy_hub", "url": "https://social.example/@savings_policy_hub", "domain": "social.example", "published_at": "2026-12-10 15:14:00", "risk_score": 77.0, "meta": {"public_handle": True}},
                    {"key": "clm1", "type": "claim", "name": "Federal household energy rebate window closes permanently in 48 hours", "url": "https://rebate-desk-news.example/emergency-utility-credit", "domain": "Claim Cluster C", "published_at": "2026-12-10 15:10:00", "risk_score": 84.0, "meta": {"cluster": "Energy-Rebate-C"}},
                ],
                "relationships": [
                    ("art1", "web1", "PUBLISHED_ON", 0.96, "Hosted on rebate-desk-news.example"),
                    ("art1", "web2", "LINKS_TO", 0.92, "Outbound CTA links directly to utility-credit-portal.example"),
                    ("acc1", "art1", "SHARED_BY", 0.85, "Promoted with countdown urgency text"),
                    ("art1", "clm1", "MAKES_CLAIM", 0.91, "Asserts false 48-hour expiration deadline"),
                ],
                "claims": [
                    {
                        "entity_key": "clm1",
                        "text": "Households must submit utility rebate forms within 48 hours or forfeit retroactive energy credits.",
                        "keywords": "energy rebate, 48 hours, emergency credit, deadline",
                        "epistemic_status": "Allegation / Contradicted by Agency Guidance",
                        "similarity_score": 0.81,
                        "cluster_label": "Energy-Rebate-C",
                    }
                ],
                "evidence": [
                    {
                        "source_url": "https://rebate-desk-news.example/emergency-utility-credit",
                        "source_title": "Rebate Desk News — Emergency Credit Deadline",
                        "source_type": "article",
                        "excerpt": "Consumers face a strict 48-hour cutoff tonight to register bank details for the retroactive utility credit.",
                        "stance": "Supporting",
                        "epistemic_category": "Allegation",
                        "published_at": "2026-12-10 15:10:00",
                        "risk_level": "High",
                        "notes": "Contains urgent countdown language and affiliate link.",
                    },
                    {
                        "source_url": "https://energy-commission.gov.example/consumer-rebates-faq",
                        "source_title": "Public Energy Commission — Rebate FAQ",
                        "source_type": "fact_check",
                        "excerpt": "Credits are applied automatically via regulated billing cycles through March 2027; no third-party registration portal is required.",
                        "stance": "Contradicting",
                        "epistemic_category": "Verified Fact",
                        "published_at": "2026-12-05 11:00:00",
                        "risk_level": "Low",
                        "notes": "Official commission advisory refutes 48-hour cutoff claim.",
                    },
                ],
            },
            {
                "title": "Public Transit Route Restructuring Fact-Check",
                "target_url": "https://metro-civic-journal.example/transit-board-schedule-2027",
                "source_type": "article",
                "summary": (
                    "Baseline verification of a local civic reporting article summarizing public transit board minutes "
                    "regarding 2027 bus route adjustments. Well-attributed and corroborated by primary agency records."
                ),
                "risk_score": 21.5,
                "risk_level": "Low",
                "created_at": "2026-12-11 09:30:00",
                "verified_facts": [
                    "Article links directly to official Transit Board Resolution #2026-44 PDF.",
                    "Author byline, publication timestamp, and editorial corrections policy are publicly listed.",
                ],
                "ai_assessment": {
                    "risk_score": 21.5,
                    "risk_level": "Low",
                    "signals": [
                        {"factor": "Primary Source Citations", "score": 15, "detail": "Direct links to official transit board resolution and budget tables."},
                        {"factor": "Neutral Tone & Hedging", "score": 18, "detail": "Balanced journalistic language without urgency imperatives."},
                        {"factor": "Temporal Profile", "score": 22, "detail": "Organic sharing pattern over 18 hours."},
                        {"factor": "Claim Consistency", "score": 31, "detail": "Matches official public record statements."},
                    ],
                    "disclaimer": (
                        "Low risk score reflects transparent sourcing and neutral linguistic profile in public text."
                    ),
                },
                "entities": [
                    {"key": "web1", "type": "website", "name": "metro-civic-journal.example", "url": "https://metro-civic-journal.example", "domain": "metro-civic-journal.example", "published_at": "2026-12-11 08:00:00", "risk_score": 18.0, "meta": {"https": True}},
                    {"key": "art1", "type": "article", "name": "Transit Board Approves 2027 Crosstown Bus Corridor Updates", "url": "https://metro-civic-journal.example/transit-board-schedule-2027", "domain": "metro-civic-journal.example", "published_at": "2026-12-11 08:00:00", "risk_score": 21.5, "meta": {"word_count": 680}},
                    {"key": "acc1", "type": "account", "name": "@metro_transit_official", "url": "https://social.example/@metro_transit_official", "domain": "social.example", "published_at": "2026-12-11 08:30:00", "risk_score": 15.0, "meta": {"public_handle": True}},
                    {"key": "clm1", "type": "claim", "name": "Line 14 express service expands to 12-minute headways starting Feb 2027", "url": "https://metro-civic-journal.example/transit-board-schedule-2027", "domain": "Claim Cluster D", "published_at": "2026-12-11 08:00:00", "risk_score": 20.0, "meta": {"cluster": "Transit-2027-D"}},
                ],
                "relationships": [
                    ("art1", "web1", "PUBLISHED_ON", 0.98, "Published on established local civic journalism site"),
                    ("acc1", "art1", "SHARED_BY", 0.70, "Referenced in public transit agency digest"),
                    ("art1", "clm1", "MAKES_CLAIM", 0.88, "Reports board-approved headway change"),
                ],
                "claims": [
                    {
                        "entity_key": "clm1",
                        "text": "Transit Board Resolution 2026-44 expands Line 14 express bus headways to 12 minutes starting February 2027.",
                        "keywords": "transit board, line 14, bus headways, resolution 2026-44",
                        "epistemic_status": "Corroborated by Public Board Minutes",
                        "similarity_score": 0.24,
                        "cluster_label": "Transit-2027-D",
                    }
                ],
                "evidence": [
                    {
                        "source_url": "https://metro-transit.gov.example/board/resolutions/2026-44",
                        "source_title": "Metro Transit Authority — Resolution 2026-44",
                        "source_type": "public_record",
                        "excerpt": "Approved 7-1: Crosstown Line 14 peak headways adjusted from 20 minutes to 12 minutes effective February 1, 2027.",
                        "stance": "Supporting",
                        "epistemic_category": "Verified Fact",
                        "published_at": "2026-12-10 17:00:00",
                        "risk_level": "Low",
                        "notes": "Primary public resolution confirms figures reported in article.",
                    },
                    {
                        "source_url": "https://metro-civic-journal.example/transit-board-schedule-2027",
                        "source_title": "Metro Civic Journal — Transit Board Schedule 2027",
                        "source_type": "article",
                        "excerpt": "Commuters along the Crosstown Line 14 corridor will see 12-minute peak service beginning February 2027 following Thursday's 7-1 vote.",
                        "stance": "Contextual",
                        "epistemic_category": "Verified Fact",
                        "published_at": "2026-12-11 08:00:00",
                        "risk_level": "Low",
                        "notes": "Accurately summarizes public board vote and includes direct resolution citation.",
                    },
                ],
            },
        ]

        for case in cases:
            cur = conn.execute(
                """
                INSERT INTO investigations (
                    title, target_url, source_type, summary, risk_score, risk_level,
                    status, created_by, created_at, verified_facts_json, ai_assessment_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case["title"],
                    case["target_url"],
                    case["source_type"],
                    case["summary"],
                    case["risk_score"],
                    case["risk_level"],
                    "Completed",
                    demo_user_id,
                    case["created_at"],
                    json.dumps(case["verified_facts"]),
                    json.dumps(case["ai_assessment"]),
                ),
            )
            inv_id = cur.lastrowid
            key_to_id = {}

            for ent in case["entities"]:
                ecur = conn.execute(
                    """
                    INSERT INTO entities (
                        investigation_id, entity_type, name, url, platform_or_domain,
                        published_at, risk_score, metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        ent["type"],
                        ent["name"],
                        ent["url"],
                        ent["domain"],
                        ent["published_at"],
                        ent["risk_score"],
                        json.dumps(ent["meta"]),
                        case["created_at"],
                    ),
                )
                key_to_id[ent["key"]] = ecur.lastrowid

            for src_key, tgt_key, rel_type, strength, desc in case["relationships"]:
                conn.execute(
                    """
                    INSERT INTO relationships (
                        investigation_id, source_entity_id, target_entity_id,
                        relationship_type, strength, description, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        key_to_id[src_key],
                        key_to_id[tgt_key],
                        rel_type,
                        strength,
                        desc,
                        case["created_at"],
                    ),
                )

            first_claim_id = None
            for clm in case["claims"]:
                ccur = conn.execute(
                    """
                    INSERT INTO claims (
                        investigation_id, entity_id, claim_text, keywords,
                        epistemic_status, similarity_score, cluster_label, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        key_to_id.get(clm["entity_key"]),
                        clm["text"],
                        clm["keywords"],
                        clm["epistemic_status"],
                        clm["similarity_score"],
                        clm["cluster_label"],
                        case["created_at"],
                    ),
                )
                if first_claim_id is None:
                    first_claim_id = ccur.lastrowid

            for ev in case["evidence"]:
                conn.execute(
                    """
                    INSERT INTO evidence (
                        investigation_id, claim_id, source_url, source_title, source_type,
                        excerpt, stance, epistemic_category, published_at, risk_level, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inv_id,
                        first_claim_id,
                        ev["source_url"],
                        ev["source_title"],
                        ev["source_type"],
                        ev["excerpt"],
                        ev["stance"],
                        ev["epistemic_category"],
                        ev["published_at"],
                        ev["risk_level"],
                        ev["notes"],
                        case["created_at"],
                    ),
                )

        conn.commit()
    finally:
        conn.close()
