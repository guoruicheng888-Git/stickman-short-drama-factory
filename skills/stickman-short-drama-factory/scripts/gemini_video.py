#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gemini video/URL analyzer.

Usage:
  python gemini_video.py --list-models
  python gemini_video.py "https://www.youtube.com/shorts/0L2RdAVUbLk"
  python gemini_video.py URL --model gemini-2.5-pro --prompt-file prompt.txt --json out.json

Key lookup order:
  1) env GEMINI_API_KEY / GOOGLE_API_KEY
  2) %USERPROFILE%\\.dsh\\gemini.key
  3) ./.gemini_key

Windows system proxy (registry) is picked up automatically by urllib.
"""
import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://generativelanguage.googleapis.com/v1beta"

DEFAULT_PROMPT = (
    "You are a shot-by-shot storyboard analyst. Watch the entire video carefully, "
    "including the audio track, on-screen text and music.\n"
    "Return a rigorous breakdown in this exact structure:\n"
    "1) one-paragraph summary of what actually happens, in order;\n"
    "2) a table of shots: index, start-end timecode (seconds, 0.1s precision), "
    "shot size, camera angle, camera movement (direction + speed), lens/focus, "
    "subject action, facial expression, dialogue or on-screen text, sound/SFX;\n"
    "3) transcript with timestamps (mark [music only] where applicable);\n"
    "4) visual style: aspect ratio, lighting, color grade, location, wardrobe, props;\n"
    "5) what is uncertain or unreadable in the video.\n"
    "Do not invent details. If something is unclear, say so explicitly."
)


def find_key():
    for env in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        v = os.environ.get(env)
        if v and v.strip():
            return v.strip(), env
    skill_key = Path(__file__).resolve().parent.parent / "key.txt"
    for p in (skill_key, Path.home() / ".dsh" / "gemini.key", Path.cwd() / ".gemini_key"):
        try:
            if p.is_file():
                v = p.read_text(encoding="utf-8").strip()
                if v:
                    return v, str(p)
        except OSError:
            pass
    return None, None


class QuotaExceeded(Exception):
    """429 after all retries: this model is temporarily out of free quota."""


_OPENER = None


def get_opener():
    global _OPENER
    if _OPENER is None:
        proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
                 or os.environ.get("ALL_PROXY") or os.environ.get("all_proxy")
                 or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy"))
        if proxy:
            _OPENER = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        else:
            _OPENER = urllib.request.build_opener()
    return _OPENER


def request(url, key, payload=None, timeout=600, retries=5):
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with get_opener().open(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            last = (e.code, body)
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                wait = min(60, 8 * (2 ** (attempt - 1))) + random.uniform(0, 2)
                print(f"[retry {attempt}/{retries-1}] HTTP {e.code}, waiting {wait:.0f}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code == 429:
                raise QuotaExceeded(format_error(e.code, body))
            raise SystemExit(format_error(e.code, body))
        except urllib.error.URLError as e:
            last = (0, str(e.reason))
            if attempt < retries:
                time.sleep(min(30, 5 * attempt))
                continue
            raise SystemExit(
                "Network error: %s\n"
                "Hint: if Google is unreachable from this machine, set HTTPS_PROXY "
                "(e.g. http://127.0.0.1:10808) or start your proxy client first." % e.reason
            )
    raise SystemExit(str(last))


def format_error(code, body):
    hints = {
        400: "Request rejected: the URL may be private, age-restricted, longer than 1h, or a file type Gemini cannot read.",
        403: "Permission denied. Typical causes: invalid/revoked key, key restricted to other APIs, or Generative Language API not enabled for the project.",
        404: "Model or endpoint not found. Run --list-models to see what your key can use.",
        429: "Quota / rate limit hit. Wait and retry, or switch to gemini-2.5-flash.",
    }
    try:
        j = json.loads(body)
        msg = j.get("error", {}).get("message", body)
        status = j.get("error", {}).get("status", "")
    except Exception:
        msg, status = body[:400], ""
    hint = hints.get(code, "")
    return f"Gemini HTTP {code} {status}: {msg}\n{hint}".strip()


def extract_text(resp):
    out = []
    for cand in resp.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if "text" in part:
                out.append(part["text"])
    return "\n".join(out).strip()


def log_usage(model, tokens, elapsed, url):
    try:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{model}\t{tokens}\t{elapsed:.1f}s\t{url}\n"
        with open(Path(__file__).with_name("usage.log"), "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass


def main():
    ap = argparse.ArgumentParser(description="Analyze a public YouTube URL with Gemini.")
    ap.add_argument("url", nargs="?", help="YouTube URL (or file_uri)")
    ap.add_argument("--model", default=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash"))
    ap.add_argument("--prompt", default=None, help="override the analysis prompt")
    ap.add_argument("--prompt-file", default=None)
    ap.add_argument("--json", dest="json_out", default=None, help="save raw response JSON")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--no-fallback", action="store_true", help="do not switch model on 429")
    args = ap.parse_args()

    key, source = find_key()
    if not key:
        raise SystemExit(
            "No API key found.\n"
            "Create one at https://aistudio.google.com/apikey , then save it to:\n"
            "  <this skill folder>\\key.txt\n"
            "or set env GEMINI_API_KEY.\n"
            "Ask the user for their key and write it to key.txt (one line, nothing else)."
        )
    print(f"[key] loaded from {source}", file=sys.stderr)

    if args.list_models:
        data = request(f"{API}/models?key={key}", key, timeout=60)
        for m in data.get("models", []):
            methods = ",".join(m.get("supportedGenerationMethods", []))
            if "generateContent" in methods:
                print(f"{m.get('name','').replace('models/','')}\t{m.get('displayName','')}\t{m.get('inputTokenLimit','')}")
        return

    if not args.url:
        raise SystemExit("Need a URL. Try: python gemini_video.py --list-models")

    prompt = args.prompt
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    if not prompt:
        prompt = DEFAULT_PROMPT

    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"file_data": {"file_uri": args.url}},
                {"text": prompt},
            ],
        }],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 8192},
    }

    t0 = time.time()
    models = [args.model]
    if not args.no_fallback:
        for m in ("gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"):
            if m not in models:
                models.append(m)

    resp = None
    used_model = None
    last_quota = None
    for model in models:
        try:
            resp = request(f"{API}/models/{model}:generateContent?key={key}", key, payload, timeout=args.timeout)
            used_model = model
            break
        except QuotaExceeded as e:
            last_quota = e
            print(f"[quota] {model} out of quota, falling back", file=sys.stderr)
    if resp is None:
        raise SystemExit(f"Every model hit quota. Last error:\n{last_quota}")

    text = extract_text(resp)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[json] saved to {args.json_out}", file=sys.stderr)
    usage = resp.get("usageMetadata", {})
    tokens = usage.get("totalTokenCount", "?")
    elapsed = time.time() - t0
    print(f"[done] {elapsed:.1f}s, model={used_model}, tokens={tokens}", file=sys.stderr)
    log_usage(used_model, tokens, elapsed, args.url)
    print(text or "(empty response)")


if __name__ == "__main__":
    main()
