"""Heuristic source-quality and publication-date checks.

The quality score is a transparent prioritization hint. It is not proof
that a publisher or an article is correct.
"""

from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import urlparse

from app.research_quality import parse_date_value


ACADEMIC_PUBLISHERS = {
    "arxiv.org", "nature.com", "science.org", "cell.com", "acm.org",
    "ieee.org", "springer.com", "sciencedirect.com", "elsevier.com",
    "wiley.com", "tandfonline.com", "jmlr.org", "openreview.net",
    "aclweb.org", "aclanthology.org", "frontiersin.org",
}

OFFICIAL_RESEARCH_OR_TECH = {
    "openai.com", "anthropic.com", "deepmind.google", "google.com",
    "microsoft.com", "aws.amazon.com", "ibm.com", "ai.meta.com",
    "nvidia.com", "huggingface.co", "cloud.google.com", "nist.gov",
}

ANALYST_AND_ESTABLISHED_PUBLISHERS = {
    "gartner.com", "forrester.com", "mckinsey.com", "deloitte.com",
    "pwc.com", "bcg.com", "accenture.com", "ft.com", "reuters.com",
    "apnews.com", "bloomberg.com", "technologyreview.com",
}

USER_PUBLISHED_PLATFORMS = {
    "medium.com", "substack.com", "blogspot.com", "wordpress.com",
}


def _domain_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def score_source(url: str, title: str = "", snippet: str = "") -> dict:
    """Return a transparent, rule-based publisher/domain quality estimate."""
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower().removeprefix("www.")
    reasons = []

    if not host:
        return {
            "quality_score": 0,
            "quality_tier": "unknown",
            "quality_category": "invalid_domain",
            "quality_reasons": ["URL has no valid hostname."],
            "quality_method": "domain_heuristic",
        }

    if host.endswith(".gov") or ".gov." in host:
        score, category = 94, "government"
        reasons.append("Government domain.")
    elif host.endswith(".edu") or ".edu." in host:
        score, category = 90, "academic_institution"
        reasons.append("Academic institution domain.")
    elif any(_domain_matches(host, d) for d in ACADEMIC_PUBLISHERS):
        score, category = 88, "academic_publisher"
        reasons.append("Recognized scholarly publisher or research repository.")
    elif any(_domain_matches(host, d) for d in OFFICIAL_RESEARCH_OR_TECH):
        score, category = 82, "official_technology_or_research"
        reasons.append("Official technology, research, or standards organization domain.")
    elif any(_domain_matches(host, d) for d in ANALYST_AND_ESTABLISHED_PUBLISHERS):
        score, category = 78, "analyst_or_established_publisher"
        reasons.append("Established analyst, consulting, or media publisher domain.")
    elif any(_domain_matches(host, d) for d in USER_PUBLISHED_PLATFORMS):
        score, category = 48, "user_published_platform"
        reasons.append("User-published platform; author and editorial review need checking.")
    else:
        score, category = 60, "unclassified_publisher"
        reasons.append("Publisher is not in the local domain reference lists.")

    if parsed.scheme == "https":
        score = min(100, score + 2)
        reasons.append("Uses HTTPS.")

    title_text = (title or "").lower()
    snippet_text = (snippet or "").lower()

    if any(word in title_text for word in ("research paper", "systematic review", "survey", "benchmark")):
        score = min(100, score + 2)
        reasons.append("Title suggests research or benchmark content; verify the article itself.")

    if not title or title.lower().startswith("untitled"):
        score = max(0, score - 5)
        reasons.append("Search result has no useful title.")

    tier = "high" if score >= 85 else "medium" if score >= 65 else "low"

    return {
        "quality_score": score,
        "quality_tier": tier,
        "quality_category": category,
        "quality_reasons": reasons,
        "quality_method": "domain_heuristic",
    }


def get_date_scope(topic: str, today: date | None = None) -> dict:
    """Infer a conservative date filter from explicit years or recency words."""
    today = today or date.today()
    import re

    years = sorted({int(value) for value in re.findall(r"\b20\d{2}\b", topic or "")})

    if years:
        return {
            "mode": "explicit_years",
            "allowed_years": years,
            "strict": True,
            "today": today.isoformat(),
            "description": "Publication year must match one of the years in the topic.",
        }

    if re.search(r"\b(latest|recent|current|newest|this year)\b", topic or "", re.I):
        return {
            "mode": "recent_window",
            "allowed_years": [],
            "strict": True,
            "window_days": 365,
            "today": today.isoformat(),
            "description": "Publication date must be within the last 365 days.",
        }

    return {
        "mode": "unfiltered",
        "allowed_years": [],
        "strict": False,
        "today": today.isoformat(),
        "description": "No strict publication-date filter was requested.",
    }


def assess_publication_date(published_date: str | None, date_scope: dict) -> dict:
    """Classify a source date and decide whether it can support this research."""
    today = date.fromisoformat(date_scope["today"])
    parsed = parse_date_value(published_date)

    if parsed is None:
        eligible = not date_scope.get("strict", False)
        return {
            "date_status": "date_unknown",
            "research_eligible_by_date": eligible,
            "date_reason": (
                "Publication date is not available in page metadata."
                if not eligible
                else "No publication date found; allowed because no strict date filter applies."
            ),
        }

    if parsed > today:
        return {
            "date_status": "future_date",
            "research_eligible_by_date": False,
            "date_reason": "Publication date is later than the current date.",
        }

    mode = date_scope.get("mode")

    if mode == "explicit_years":
        allowed_years = set(date_scope.get("allowed_years", []))
        if parsed.year not in allowed_years:
            return {
                "date_status": "out_of_date_range",
                "research_eligible_by_date": False,
                "date_reason": (
                    f"Publication year {parsed.year} does not match "
                    f"requested year(s) {sorted(allowed_years)}."
                ),
            }

    elif mode == "recent_window":
        window_days = int(date_scope.get("window_days", 365))
        if parsed < today - timedelta(days=window_days):
            return {
                "date_status": "out_of_date_range",
                "research_eligible_by_date": False,
                "date_reason": f"Publication date is older than {window_days} days.",
            }

    return {
        "date_status": "date_eligible",
        "research_eligible_by_date": True,
        "date_reason": "Publication date matches the requested date scope.",
    }
