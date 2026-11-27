"""Reproducible read-only audit script for Divar public access and compliance checks.

Usage:
    python scripts/audit_divar.py --robots-only
    python scripts/audit_divar.py --full
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from typing import Any

USER_AGENT = "HomeScopeAI-ResearchAudit/1.0 (polite-read-only-audit)"
ROBOTS_URL = "https://divar.ir/robots.txt"
BROWSE_URL = "https://divar.ir/s/tehran/buy-apartment"
PLACES_URL = "https://map.divarcdn.com/places-web.json"


def safe_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    encoded_path = urllib.parse.quote(parsed.path, safe="/:@!$&'()*+,;=")
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, encoded_path, parsed.query, parsed.fragment)
    )


def fetch_text(url: str) -> tuple[int, str, str]:
    req = urllib.request.Request(
        safe_url(url),
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status, resp.geturl(), resp.read().decode("utf-8", errors="replace")


def check_robots() -> dict[str, Any]:
    status, final_url, body = fetch_text(ROBOTS_URL)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(body.splitlines())

    probes = [
        "https://divar.ir/s/tehran/buy-apartment",
        "https://divar.ir/s/tehran/buy-apartment?page=1",
        "https://divar.ir/v/gawDXj5n",
        "https://divar.ir/s/tehran/buy-apartment?q=test",
        "https://divar.ir/my-divar/my-posts",
        "https://divar.ir/new",
        "https://divar.ir/adminbot",
    ]
    return {
        "robots_status": status,
        "robots_url": final_url,
        "raw_lines": body.strip().splitlines(),
        "url_checks": {u: rp.can_fetch("*", u) for u in probes},
    }


def check_public_ssr() -> dict[str, Any]:
    status, final_url, html = fetch_text(BROWSE_URL)
    ld_blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.S,
    )
    apartments = json.loads(ld_blocks[2]) if len(ld_blocks) > 2 else []
    m = re.search(r"window\.__PRELOADED_STATE__\s*=\s*(\{.*?\});?\s*</script>", html, re.S)
    state = json.loads(m.group(1)) if m else {}
    nb = state.get("nb", {})

    detail_summary: dict[str, Any] = {}
    if apartments:
        time.sleep(3.0)
        d_url = apartments[0]["url"]
        d_status, d_final, d_html = fetch_text(d_url)
        dm = re.search(
            r"window\.__PRELOADED_STATE__\s*=\s*(\{.*?\});?\s*</script>", d_html, re.S
        )
        d_state = json.loads(dm.group(1)) if dm else {}
        post = d_state.get("currentPost", {}).get("post", {})
        sections = post.get("sections", {})
        detail_summary = {
            "status": d_status,
            "final_url": d_final,
            "token": post.get("token"),
            "section_keys": list(sections.keys()) if isinstance(sections, dict) else [],
            "has_ssr_unauthorized": d_state.get("currentPost", {}).get(
                "hasSSRUnauthorizedError"
            ),
        }

    return {
        "browse_status": status,
        "browse_url": final_url,
        "jsonld_block_count": len(ld_blocks),
        "jsonld_apartment_count": len(apartments),
        "list_widgets_count": len(nb.get("listWidgets", [])),
        "has_ssr_unauthorized": nb.get("hasSSRUnauthorizedError"),
        "detail_sample": detail_summary,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Divar compliance and SSR audit tool")
    parser.add_argument(
        "--robots-only",
        action="store_true",
        help="Check robots.txt rules only without fetching listing pages",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Also perform a single polite SSR browse + detail page structure check",
    )
    args = parser.parse_args()

    result: dict[str, Any] = {"robots": check_robots()}
    if args.full and not args.robots_only:
        time.sleep(2.5)
        result["ssr_audit"] = check_public_ssr()

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
