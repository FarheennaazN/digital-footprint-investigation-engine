import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


URGENCY_LEXICON = {
    "breaking",
    "urgent",
    "secret",
    "cover-up",
    "coverup",
    "delete",
    "deleted",
    "leaked",
    "immediately",
    "shocking",
    "exposed",
    "undisclosed",
    "mandatory",
    "expires",
    "tonight",
    "before officials",
    "hide the truth",
    "share immediately",
    "share this",
    "mainstream",
    "unconfirmed",
    "rumor",
}

ATTRIBUTION_CUES = {
    "according to",
    "resolution",
    "report",
    "published",
    "minutes",
    "docket",
    "study",
    "dataset",
    "agency",
    "official",
    "university",
    "ledger",
    "doi",
}

CLAIM_VERBS = (
    "contains",
    "confirmed",
    "confirms",
    "closes",
    "expands",
    "must",
    "requires",
    "pulling",
    "banned",
    "issued",
    "scheduled",
    "detected",
    "will",
    "causes",
    "forfeit",
)


def extract_keywords(text: str, top_k: int = 8) -> List[str]:
    """Extract top informative keywords/bigrams via TF-IDF on sentence chunks."""
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if len(s.strip()) > 12]
    if not sentences:
        sentences = [text]

    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=80,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9-]{2,}\b",
        )
        matrix = vectorizer.fit_transform(sentences)
        scores = np.asarray(matrix.mean(axis=0)).ravel()
        terms = vectorizer.get_feature_names_out()
        ranked_idx = np.argsort(scores)[::-1]
        keywords = []
        for idx in ranked_idx:
            term = terms[idx]
            if len(term) > 2:
                keywords.append(term)
            if len(keywords) >= top_k:
                break
        return keywords
    except ValueError:
        words = re.findall(r"\b[a-zA-Z]{4,}\b", text.lower())
        seen = []
        for w in words:
            if w not in seen:
                seen.append(w)
            if len(seen) >= top_k:
                break
        return seen


def extract_claims(text: str, max_claims: int = 4) -> List[Dict[str, str]]:
    """Extract assertion-bearing sentences clearly labeled as unverified allegations."""
    raw_sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    candidates: List[Tuple[int, str]] = []

    for sent in raw_sentences:
        s_clean = sent.strip()
        if len(s_clean) < 30 or len(s_clean) > 320:
            continue
        low = s_clean.lower()
        score = 0
        if any(v in low for v in CLAIM_VERBS):
            score += 2
        if re.search(r"\b\d+(?:\.\d+)?%?\b", low):
            score += 1
        if any(u in low for u in URGENCY_LEXICON):
            score += 1
        if score > 0:
            candidates.append((score, s_clean))

    if not candidates and raw_sentences:
        first = raw_sentences[0].strip()
        if len(first) >= 25:
            candidates.append((1, first[:280]))

    candidates.sort(key=lambda x: x[0], reverse=True)
    results = []
    seen_texts = set()
    for _, sentence in candidates:
        if sentence in seen_texts:
            continue
        seen_texts.add(sentence)
        results.append(
            {
                "claim_text": sentence,
                "epistemic_status": "Allegation / Extracted Claim (Unverified)",
            }
        )
        if len(results) >= max_claims:
            break
    return results


def compute_corpus_similarity(target_text: str, corpus_texts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Compare target text against existing stored claims/articles using TF-IDF cosine similarity."""
    if not corpus_texts or not target_text.strip():
        return []

    docs = [target_text] + [item["text"] for item in corpus_texts]
    try:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        tfidf = vectorizer.fit_transform(docs)
        sims = cosine_similarity(tfidf[0:1], tfidf[1:]).ravel()
    except ValueError:
        return []

    matches = []
    for idx, sim_val in enumerate(sims):
        score = round(float(sim_val), 3)
        if score >= 0.12:
            item = corpus_texts[idx]
            matches.append(
                {
                    "investigation_id": item.get("investigation_id"),
                    "title": item.get("title", "Stored Record"),
                    "text": item.get("text", "")[:220],
                    "similarity": score,
                    "similarity_pct": round(score * 100, 1),
                }
            )
    matches.sort(key=lambda x: x["similarity"], reverse=True)
    return matches[:5]


def _classify_risk_level(score: float) -> str:
    if score >= 75:
        return "High"
    if score >= 55:
        return "Elevated"
    if score >= 35:
        return "Moderate"
    return "Low"


def analyze_document(
    doc: Dict[str, Any],
    corpus_texts: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run full explainable NLP and metadata risk assessment on a scraped or submitted document."""
    text = doc.get("text", "")
    title = doc.get("title", "")
    combined = f"{title}. {text}".strip()
    low = combined.lower()

    keywords = extract_keywords(combined, top_k=8)
    extracted_claims = extract_claims(text or title, max_claims=4)

    # 1. Sensational / urgency framing signal (0-100)
    urgency_hits = [kw for kw in URGENCY_LEXICON if kw in low]
    caps_words = re.findall(r"\b[A-Z]{4,}\b", combined)
    excl_count = combined.count("!")
    urgency_score = min(100.0, len(urgency_hits) * 16.0 + min(len(caps_words), 5) * 6.0 + min(excl_count, 5) * 5.0)

    # 2. Attribution & verification deficit (0-100)
    attribution_hits = [cue for cue in ATTRIBUTION_CUES if cue in low]
    has_author = doc.get("author") not in {"", "Not publicly listed", None}
    has_date = doc.get("published_at") not in {"", "Not publicly specified", None}
    outbound_count = len(doc.get("outbound_domains", []))

    transparency_points = 0
    if has_author:
        transparency_points += 25
    if has_date:
        transparency_points += 20
    transparency_points += min(30, len(attribution_hits) * 12)
    transparency_points += min(25, outbound_count * 10)
    attribution_deficit_score = max(10.0, 100.0 - transparency_points)

    # 3. Cross-source similarity signal (0-100)
    similarity_matches = compute_corpus_similarity(combined, corpus_texts or [])
    max_sim = similarity_matches[0]["similarity"] if similarity_matches else 0.0
    similarity_score = round(min(100.0, max_sim * 105.0), 1)

    # 4. Amplification / multi-entity cross-reference indicator (0-100)
    mention_count = len(doc.get("mentioned_accounts", []))
    cross_domain_count = len(doc.get("outbound_domains", []))
    amplification_score = min(100.0, mention_count * 18.0 + cross_domain_count * 12.0 + (15.0 if max_sim >= 0.4 else 0.0))

    # Weighted composite risk indicator (never treated as proof)
    composite = round(
        0.30 * urgency_score
        + 0.25 * attribution_deficit_score
        + 0.28 * similarity_score
        + 0.17 * amplification_score,
        1,
    )
    risk_level = _classify_risk_level(composite)

    signals = [
        {
            "factor": "Sensational & Urgency Framing",
            "score": round(urgency_score, 1),
            "detail": (
                f"Detected {len(urgency_hits)} urgency/alarm cues ({', '.join(urgency_hits[:4])})"
                if urgency_hits
                else "Low urgency or alarmist vocabulary detected."
            ),
        },
        {
            "factor": "Source Attribution Deficit",
            "score": round(attribution_deficit_score, 1),
            "detail": (
                f"Author: {doc.get('author')}; Date: {doc.get('published_at')}; "
                f"{len(attribution_hits)} citation cues and {outbound_count} outbound domains."
            ),
        },
        {
            "factor": "Cross-Corpus Claim Similarity",
            "score": similarity_score,
            "detail": (
                f"Highest TF-IDF similarity is {round(max_sim * 100, 1)}% against stored case '{similarity_matches[0]['title']}'."
                if similarity_matches
                else "No strong lexical overlap (>12%) found in current investigation corpus."
            ),
        },
        {
            "factor": "Cross-Account / Domain Amplification Indicators",
            "score": round(amplification_score, 1),
            "detail": (
                f"Observed {mention_count} public handle reference(s) and {cross_domain_count} outbound domain link(s)."
            ),
        },
    ]

    verified_facts = [
        f"Public URL/Source Domain Observed: {doc.get('domain', 'unknown')}",
        f"Extracted Word Count: {doc.get('word_count', 0)} words (Mode: {doc.get('fetch_mode', 'public')})",
        f"Publicly Listed Author: {doc.get('author', 'Not publicly listed')}",
        f"Publicly Listed Timestamp: {doc.get('published_at', 'Not publicly specified')}",
    ]
    if doc.get("outbound_domains"):
        verified_facts.append(f"Outbound Linked Domains: {', '.join(doc['outbound_domains'][:6])}")

    return {
        "keywords": keywords,
        "extracted_claims": extracted_claims,
        "similarity_matches": similarity_matches,
        "risk_score": composite,
        "risk_level": risk_level,
        "signals": signals,
        "verified_facts": verified_facts,
        "epistemic_notice": (
            "Distinction Notice: Verified Facts reflect directly observed public metadata; "
            "Extracted Claims are unverified allegations; AI Risk Scores reflect statistical/linguistic indicators "
            "and must NEVER be interpreted as proof of misinformation or malicious intent."
        ),
    }


def _parse_dt(ts: str) -> Optional[datetime]:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(ts.strip()[:19], fmt)
        except ValueError:
            continue
    return None


def detect_coordination_and_similarity(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Analyze a list of public items ({id, label, account, text, timestamp})
    for repeated claim similarity (TF-IDF cosine) and tight temporal clustering.
    """
    valid_items = [it for it in items if (it.get("text") or "").strip()]
    if len(valid_items) < 2:
        return {
            "pairs": [],
            "clusters": [],
            "coordination_score": 0.0,
            "coordination_level": "Low",
            "summary": "At least 2 public items are required for pairwise similarity and timing comparison.",
        }

    texts = [it["text"] for it in valid_items]
    try:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        tfidf = vectorizer.fit_transform(texts)
        sim_matrix = cosine_similarity(tfidf)
    except ValueError:
        sim_matrix = np.zeros((len(valid_items), len(valid_items)))

    pairs = []
    high_sim_pairs = 0
    burst_pairs = 0

    for i in range(len(valid_items)):
        for j in range(i + 1, len(valid_items)):
            sim = float(sim_matrix[i, j])
            if sim < 0.20:
                continue

            dt_i = _parse_dt(valid_items[i].get("timestamp", ""))
            dt_j = _parse_dt(valid_items[j].get("timestamp", ""))
            minutes_apart: Optional[float] = None
            if dt_i and dt_j:
                minutes_apart = round(abs((dt_i - dt_j).total_seconds()) / 60.0, 1)

            temporal_flag = minutes_apart is not None and minutes_apart <= 60.0 and sim >= 0.45
            if sim >= 0.50:
                high_sim_pairs += 1
            if temporal_flag:
                burst_pairs += 1

            reasons = [f"{round(sim * 100, 1)}% TF-IDF lexical overlap"]
            if minutes_apart is not None:
                reasons.append(f"published {minutes_apart} min apart")
                if temporal_flag:
                    reasons.append("tight temporal burst window (<= 60 min)")

            pairs.append(
                {
                    "source_label": valid_items[i].get("label", f"Item {i+1}"),
                    "source_account": valid_items[i].get("account", "Unknown"),
                    "target_label": valid_items[j].get("label", f"Item {j+1}"),
                    "target_account": valid_items[j].get("account", "Unknown"),
                    "similarity": round(sim, 3),
                    "similarity_pct": round(sim * 100, 1),
                    "minutes_apart": minutes_apart,
                    "temporal_burst": temporal_flag,
                    "explanation": "; ".join(reasons),
                }
            )

    pairs.sort(key=lambda x: (x["temporal_burst"], x["similarity"]), reverse=True)
    max_sim = max((p["similarity"] for p in pairs), default=0.0)
    coord_score = round(min(100.0, max_sim * 60.0 + burst_pairs * 18.0 + high_sim_pairs * 10.0), 1)
    coord_level = _classify_risk_level(coord_score)

    return {
        "pairs": pairs[:20],
        "coordination_score": coord_score,
        "coordination_level": coord_level,
        "high_similarity_pairs": high_sim_pairs,
        "temporal_burst_pairs": burst_pairs,
        "summary": (
            f"Evaluated {len(valid_items)} public records: detected {high_sim_pairs} high-similarity pair(s) "
            f"and {burst_pairs} tight temporal burst pair(s) within 60 minutes. "
            "Note: Statistical timing & text similarity indicators do not prove malicious intent."
        ),
    }
