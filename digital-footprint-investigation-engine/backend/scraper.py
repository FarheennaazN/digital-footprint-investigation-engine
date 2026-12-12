import ipaddress
import re
import socket
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse, urljoin

from config import Config

try:
    import requests
    from bs4 import BeautifulSoup

    HAS_BS4_REQUESTS = True
except ImportError:
    HAS_BS4_REQUESTS = False


BUILTIN_PUBLIC_SAMPLES: Dict[str, Dict[str, Any]] = {
    "https://civicpulse-report.example/alerts/metro-water-notice": {
        "title": "Urgent Metro Water Alert: Unlisted Chemical Spike Reported in Zone 4",
        "domain": "civicpulse-report.example",
        "author": "Unattributed Staff Desk",
        "published_at": "2026-12-08 13:50:00",
        "meta_description": "Residents warned of possible contamination in Zone 4 water pipes.",
        "text": (
            "Unconfirmed sources indicate Zone 4 reservoirs detected elevated industrial solvents this morning. "
            "Municipal Zone 4 tap water contains undisclosed industrial solvents requiring immediate boil notice. "
            "Share this warning immediately before officials delete the internal alert. "
            "Multiple accounts including @metro_watch_feed and @civic_alerts_now posted identical notices "
            "linking back to https://dailybrief-wire.example/metro-water-warning."
        ),
        "outbound_domains": ["dailybrief-wire.example"],
        "mentioned_accounts": ["@metro_watch_feed", "@civic_alerts_now"],
    },
    "https://metro-civic-journal.example/transit-board-schedule-2027": {
        "title": "Transit Board Approves 2027 Crosstown Bus Corridor Updates",
        "domain": "metro-civic-journal.example",
        "author": "Elena Vance, Civic Affairs Reporter",
        "published_at": "2026-12-11 08:00:00",
        "meta_description": "Official summary of Metro Transit Resolution 2026-44.",
        "text": (
            "According to Metro Transit Authority Resolution 2026-44 published on Thursday, Line 14 express service "
            "expands to 12-minute peak headways beginning February 1, 2027. "
            "The board approved the budget adjustment by a 7-1 vote, according to official minutes posted at "
            "https://metro-transit.gov.example/board/resolutions/2026-44 and summarized by @metro_transit_official."
        ),
        "outbound_domains": ["metro-transit.gov.example"],
        "mentioned_accounts": ["@metro_transit_official"],
    },
    "https://health-rumor-watch.example/vitamin-patch-recall-claim": {
        "title": "BREAKING: Secret Recall of All Pharmacy Vitamin Patches Starting Midnight",
        "domain": "health-rumor-watch.example",
        "author": "",
        "published_at": "2026-12-11 11:20:00",
        "meta_description": "Viral post claiming an emergency nationwide recall of OTC vitamin patches.",
        "text": (
            "BREAKING: Every pharmacy chain is quietly pulling all vitamin patches off shelves at midnight due to a secret directive. "
            "Share this urgent alert with your family right now before mainstream outlets hide the truth! "
            "Posts from @wellness_leak_alert and @daily_remedy_wire repeat that regulators issued an undisclosed ban, "
            "though no docket number is provided. See mirror at https://supplement-buzz.example/midnight-ban."
        ),
        "outbound_domains": ["supplement-buzz.example"],
        "mentioned_accounts": ["@wellness_leak_alert", "@daily_remedy_wire"],
    },
}


class _FallbackHTMLParser(HTMLParser):
    """Lightweight stdlib HTML text and metadata extractor when BeautifulSoup is unavailable."""

    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.skip_depth = 0
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []
        self.links: List[str] = []
        self.meta: Dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_l in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1
        elif tag_l == "title":
            self.in_title = True
        elif tag_l == "a" and "href" in attr_map:
            self.links.append(attr_map["href"])
        elif tag_l == "meta":
            key = (attr_map.get("name") or attr_map.get("property") or "").lower()
            val = attr_map.get("content", "")
            if key and val:
                self.meta[key] = val

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in {"script", "style", "noscript", "svg"} and self.skip_depth > 0:
            self.skip_depth -= 1
        elif tag_l == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if not cleaned:
            return
        if self.in_title:
            self.title_parts.append(cleaned)
        elif self.skip_depth == 0:
            self.text_parts.append(cleaned)


def _is_disallowed_ip(ip_str: str) -> bool:
    """Block loopback, private, link-local, multicast, and reserved IPs (SSRF protection)."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        )
    except ValueError:
        return True


def validate_public_url(url: str) -> Tuple[bool, str]:
    """Validate that URL is syntactically valid HTTP(S) and points to a public host."""
    if not url or not isinstance(url, str):
        return False, "Please provide a valid URL."
    url = url.strip()
    if len(url) > 1024:
        return False, "URL exceeds maximum allowed length (1024 characters)."

    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False, "Only public http:// and https:// URLs are permitted."
    if not parsed.netloc or not parsed.hostname:
        return False, "URL must include a valid domain hostname."
    if parsed.username or parsed.password:
        return False, "URLs containing embedded usernames or passwords are not permitted."
    try:
        _ = parsed.port
    except ValueError:
        return False, "URL contains an invalid port number."

    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        return False, "Localhost and internal network hosts are blocked for security."

    # Allow built-in .example demonstration URLs without DNS lookup
    if hostname.endswith(".example") and url in BUILTIN_PUBLIC_SAMPLES:
        return True, ""

    try:
        ip_obj = ipaddress.ip_address(hostname)
        if _is_disallowed_ip(str(ip_obj)):
            return False, "Private or internal IP addresses are not permitted."
    except ValueError:
        # Domain name: verify DNS resolution doesn't point to private/loopback IP
        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                ip_resolved = info[4][0]
                if _is_disallowed_ip(ip_resolved):
                    return False, "Target domain resolves to a restricted/private IP address."
        except socket.gaierror:
            # If offline or unresolvable, return descriptive error unless it's a built-in sample
            return False, f"Could not resolve public hostname '{hostname}'. Check the URL or network connectivity, or analyze pasted public text."

    return True, ""


def _extract_handles_and_domains(text: str, links: List[str], base_domain: str) -> Tuple[List[str], List[str]]:
    handles = sorted(set(re.findall(r"(?<![A-Za-z0-9_])@[A-Za-z0-9_]{3,30}", text)))
    domains = set()
    for href in links:
        parsed = urlparse(href)
        if parsed.scheme in {"http", "https"} and parsed.hostname:
            dom = parsed.hostname.lower()
            if dom != base_domain:
                domains.add(dom)
    return handles[:15], sorted(domains)[:20]


def _parse_html_content(html_text: str, url: str) -> Dict[str, Any]:
    parsed_url = urlparse(url)
    base_domain = (parsed_url.hostname or "").lower()

    if HAS_BS4_REQUESTS:
        soup = BeautifulSoup(html_text, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        title = (soup.title.string or "").strip() if soup.title and soup.title.string else base_domain
        meta_desc = ""
        author = ""
        published_at = ""
        for meta in soup.find_all("meta"):
            key = (meta.get("name") or meta.get("property") or "").lower()
            val = (meta.get("content") or "").strip()
            if not val:
                continue
            if key in {"description", "og:description"} and not meta_desc:
                meta_desc = val
            elif key in {"author", "article:author", "parsely-author"} and not author:
                author = val
            elif key in {"article:published_time", "pubdate", "publishdate", "date"} and not published_at:
                published_at = val[:19].replace("T", " ")

        links = [a.get("href", "") for a in soup.find_all("a", href=True)]
        # Prefer semantic article containers to avoid menus, sidebars and related-story cards.
        main = soup.find("article") or soup.find("main") or soup.find(attrs={"role": "main"})
        content_root = main or soup.body or soup
        for noisy in content_root.find_all(["nav", "header", "footer", "aside", "form"]):
            noisy.decompose()
        blocks = [el.get_text(" ", strip=True) for el in content_root.find_all(["h1", "h2", "h3", "p", "blockquote"])]
        body_text = " ".join(b for b in blocks if len(b) > 35)
        if not body_text:
            body_text = content_root.get_text(" ", strip=True)
    else:
        parser = _FallbackHTMLParser()
        parser.feed(html_text)
        title = " ".join(parser.title_parts).strip() or base_domain
        meta_desc = parser.meta.get("description") or parser.meta.get("og:description") or ""
        author = parser.meta.get("author") or parser.meta.get("article:author") or ""
        published_at = (
            parser.meta.get("article:published_time")
            or parser.meta.get("pubdate")
            or parser.meta.get("date")
            or ""
        )[:19].replace("T", " ")
        links = parser.links
        body_text = " ".join(parser.text_parts)

    body_text = re.sub(r"\s+", " ", body_text).strip()
    handles, outbound_domains = _extract_handles_and_domains(body_text, links, base_domain)

    # Respect access controls: detect login walls without bypassing them
    lower_sample = (title + " " + body_text[:600]).lower()
    if len(body_text) < 120 and any(tok in lower_sample for tok in ["sign in", "log in", "login required", "captcha", "access denied"]):
        raise PermissionError(
            "Target page appears gated by authentication, paywall, or anti-bot access controls. "
            "This platform only analyzes openly accessible public content."
        )

    return {
        "url": url,
        "domain": base_domain,
        "title": title[:220],
        "meta_description": meta_desc[:400],
        "author": author[:120] if author else "Not publicly listed",
        "published_at": published_at if published_at else "Not publicly specified",
        "text": body_text[:12000],
        "word_count": len(body_text.split()),
        "outbound_domains": outbound_domains,
        "mentioned_accounts": handles,
        "fetch_mode": "live_public_http",
    }


def fetch_public_url(url: str) -> Dict[str, Any]:
    """Fetch and parse publicly accessible HTML content from a validated URL."""
    url = url.strip()
    if url in BUILTIN_PUBLIC_SAMPLES:
        sample = BUILTIN_PUBLIC_SAMPLES[url]
        return {
            "url": url,
            "domain": sample["domain"],
            "title": sample["title"],
            "meta_description": sample["meta_description"],
            "author": sample["author"] or "Not publicly listed",
            "published_at": sample["published_at"],
            "text": sample["text"],
            "word_count": len(sample["text"].split()),
            "outbound_domains": sample["outbound_domains"],
            "mentioned_accounts": sample["mentioned_accounts"],
            "fetch_mode": "public_sample_fixture",
        }

    ok, err = validate_public_url(url)
    if not ok:
        raise ValueError(err)

    headers = {"User-Agent": Config.USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
    if HAS_BS4_REQUESTS:
        current_url = url
        resp = None
        # Validate every redirect target; automatic redirects can otherwise bypass
        # the initial SSRF check and reach localhost/private network addresses.
        for _ in range(4):
            ok, err = validate_public_url(current_url)
            if not ok:
                raise ValueError(f"Redirect blocked: {err}")
            try:
                resp = requests.get(
                    current_url, headers=headers, timeout=(4, Config.REQUEST_TIMEOUT),
                    allow_redirects=False, stream=True,
                )
            except requests.RequestException as exc:
                raise ConnectionError(f"Unable to fetch public URL: {exc}") from exc
            if resp.status_code in {301, 302, 303, 307, 308}:
                location = resp.headers.get("Location")
                resp.close()
                if not location:
                    raise ConnectionError("Target returned a redirect without a Location header.")
                current_url = urljoin(current_url, location)
                continue
            break
        else:
            raise ConnectionError("Too many redirects (maximum 4).")

        if resp is None:
            raise ConnectionError("Unable to retrieve target page.")
        try:
            if resp.status_code in {401, 403, 407}:
                raise PermissionError(
                    f"Access declined (HTTP {resp.status_code}). The site restricts automated or unauthenticated access."
                )
            if resp.status_code >= 400:
                raise ConnectionError(f"Target server returned HTTP {resp.status_code}.")
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "text" not in ctype:
                raise ValueError(f"Unsupported content type '{ctype}'. Only public HTML/text pages are analyzed.")
            chunks = []
            total = 0
            for chunk in resp.iter_content(chunk_size=16384, decode_unicode=True):
                if not chunk:
                    continue
                if isinstance(chunk, bytes):
                    chunk = chunk.decode(resp.encoding or "utf-8", errors="replace")
                total += len(chunk)
                if total > 500000:
                    break
                chunks.append(chunk)
            return _parse_html_content("".join(chunks), current_url)
        finally:
            resp.close()

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=Config.REQUEST_TIMEOUT) as resp:
            status = getattr(resp, "status", 200)
            if status in {401, 403, 407}:
                raise PermissionError(f"Access declined (HTTP {status}).")
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "text" not in ctype:
                raise ValueError(f"Unsupported content type '{ctype}'.")
            raw = resp.read(500000).decode("utf-8", errors="replace")
            return _parse_html_content(raw, resp.geturl())
    except urllib.error.HTTPError as exc:
        if exc.code in {401, 403, 407}:
            raise PermissionError(f"Access declined (HTTP {exc.code}).") from exc
        raise ConnectionError(f"Target server returned HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise ConnectionError(f"Unable to fetch public URL: {exc.reason}") from exc


def build_manual_text_payload(url: str, title: str, text: str, published_at: str = "") -> Dict[str, Any]:
    """Create structured document payload from user-supplied public text and optional URL."""
    clean_text = re.sub(r"\s+", " ", (text or "").strip())
    if len(clean_text) < 30:
        raise ValueError("Please provide at least 30 characters of publicly visible text to analyze.")

    domain = "manual-public-excerpt"
    clean_url = (url or "").strip()
    if clean_url:
        parsed = urlparse(clean_url)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Reference URL must start with http:// or https:// and include a valid domain.")
        domain = parsed.hostname.lower()
    else:
        clean_url = "https://public-excerpt.example/submitted-text"

    handles = sorted(set(re.findall(r"(?<![A-Za-z0-9_])@[A-Za-z0-9_]{3,30}", clean_text)))
    linked_urls = re.findall(r"https?://[^\s<>\"']+", clean_text)
    outbound_domains = sorted(
        {
            urlparse(u).hostname.lower()
            for u in linked_urls
            if urlparse(u).hostname and urlparse(u).hostname.lower() != domain
        }
    )

    return {
        "url": clean_url,
        "domain": domain,
        "title": (title or "").strip()[:220] or f"Public Content Analysis ({domain})",
        "meta_description": clean_text[:220],
        "author": "Submitted Public Excerpt",
        "published_at": published_at.strip() or "Not publicly specified",
        "text": clean_text[:12000],
        "word_count": len(clean_text.split()),
        "outbound_domains": outbound_domains[:20],
        "mentioned_accounts": handles[:15],
        "fetch_mode": "public_text_submission",
    }
