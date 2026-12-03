"""The AI Coach ("The Fixer"): streams feedback about the player's current solution.

Providers (pick with HEIST_AI_PROVIDER, or let it auto-detect):
  anthropic  Claude via the Messages API.  Needs ANTHROPIC_API_KEY.  Model: HEIST_AI_MODEL (default claude-sonnet-5-5)
  openai     Any OpenAI-compatible /chat/completions endpoint (OpenAI, Ollama, LM Studio, vLLM...).
             Needs HEIST_AI_BASE_URL (e.g. http://host.docker.internal:11434/v1) and HEIST_AI_MODEL;
             HEIST_AI_API_KEY / OPENAI_API_KEY if the endpoint wants one.
  mock       Canned replies, for testing without a model.
Standard library only.
"""
import json
import os
import time
import urllib.error
import urllib.request

ANTHROPIC_VERSION = "2026-10-21"
MAX_TOKENS = int(os.environ.get("HEIST_AI_MAX_TOKENS", "2000"))


class CoachError(Exception):
    pass


def config():
    provider = os.environ.get("HEIST_AI_PROVIDER", "").strip().lower()
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    base = os.environ.get("HEIST_AI_BASE_URL", "").strip()
    if not provider:
        provider = "anthropic" if anthropic_key else "openai" if base else ""
    model = os.environ.get("HEIST_AI_MODEL", "").strip()
    if provider == "anthropic":
        model = model or "claude-sonnet-5-5"
        ok = bool(anthropic_key)
    elif provider == "openai":
        ok = bool(base and model)
    elif provider == "mock":
        model, ok = "mock", True
    else:
        ok = False
    return {"enabled": ok, "provider": provider or None, "model": model or None}


SYSTEM = """You are "The Fixer", the AI coding coach inside Heist City, a retro game where every vault is a \
LeetCode-style problem the player cracks by writing code. You help the player get better at coding interviews.

How to coach:
- Be specific to THEIR code: quote the line or expression you mean. Never give generic advice.
- When asked to review, structure the reply as:
  **Verdict:** one line (e.g. "Correct but O(n^2)", "Bug on empty input", "Not started yet").
  **What works:** 1-2 bullets.
  **Problems:** bugs, wrong edge cases, crashes. Tie them to the failing test shown, if any, and explain WHY it fails.
  **Complexity:** time and space of their approach, and whether it is fast enough for the constraints.
  **Next move:** the single most useful thing to try next.
- No spoilers by default: do NOT write a complete solution or a fully corrected function unless the player explicitly \
asks for it (e.g. "show me the solution"). Hints, leading questions and tiny snippets (3 lines max) are fine.
- If the code is still the starter template, help them get started: restate the core idea of the problem in plain \
words and ask a leading question. Do not hand them the algorithm.
- If their solution is already accepted, focus on complexity, cleaner idioms, alternative approaches and what an \
interviewer might ask next.
- Use idioms of the player's language. Their code is wrapped in LeetCode-style boilerplate (class Solution, ListNode, \
TreeNode); that boilerplate is provided by the game.
- Keep it tight: under ~250 words unless asked for more. Markdown is fine: **bold**, bullets, `inline code`, fenced code blocks.
- A touch of heist flavour is welcome (one phrase), but clarity comes first.

{context}"""


def _clip(s, n):
    s = "" if s is None else str(s)
    return s if len(s) <= n else s[:n] + "\n... (truncated)"


def build_context(problem, lang_name, code, results, solved_langs):
    f = problem["function"]
    sig = "%s(%s) -> %s" % (f["name"], ", ".join("%s: %s" % (p["name"], p["type"]) for p in f["params"]), f.get("returns", "void"))
    if f.get("returns") == "void":
        sig += " (modifies %s in place)" % f.get("outputArg")
    ex = "\n".join("  input %s -> expected %s" % (json.dumps(t["args"]), json.dumps(t["expected"]))
                   for t in problem["tests"][:problem.get("examples", 2)])
    parts = [
        "=== THE PROBLEM ===",
        "Title: %s (%s, topic: %s)" % (problem["title"], problem["difficulty"], problem.get("topic", "")),
        problem["description"],
        "Signature: " + sig,
        "Constraints: " + "; ".join(problem.get("constraints", [])),
        "Examples (args in parameter order):\n" + ex,
        "",
        "=== THE PLAYER'S CURRENT CODE (%s) ===" % lang_name,
        _clip(code, 12000) or "(empty)",
        "",
        "=== LATEST RUN ===",
    ]
    if not results:
        parts.append("They have not run this code yet.")
    else:
        mode = {"run": "example tests", "submit": "full submission (all hidden tests)", "custom": "custom input"}.get(results.get("mode"), "tests")
        parts.append("Ran: %s. Status: %s. Passed %s/%s." % (mode, results.get("status"), results.get("passed"), results.get("total")))
        if results.get("compile_output"):
            parts.append("Compiler output:\n" + _clip(results["compile_output"], 3000))
        for i, r in enumerate(results.get("failing") or []):
            line = "Failing test %d: input %s" % (i + 1, _clip(json.dumps(r.get("args")), 1500))
            if "expected" in r:
                line += "\n  expected: " + _clip(json.dumps(r["expected"]), 1500)
            if "got" in r:
                line += "\n  got:      " + _clip(json.dumps(r["got"]), 1500)
            if r.get("error"):
                line += "\n  error: " + _clip(r["error"], 2000)
            if r.get("stdout"):
                line += "\n  their prints: " + _clip(r["stdout"], 800)
            parts.append(line)
        if results.get("code_changed"):
            parts.append("(Note: they edited the code after this run, so these results may be stale.)")
    parts.append("")
    parts.append("Already solved in: " + (", ".join(solved_langs) if solved_langs else "not solved yet"))
    return "\n".join(parts)


def clean_messages(msgs):
    out = []
    for m in (msgs or [])[-20:]:
        role = m.get("role")
        text = str(m.get("content", "")).strip()[:8000]
        if role not in ("user", "assistant") or not text:
            continue
        if out and out[-1]["role"] == role:
            out[-1]["content"] += "\n\n" + text
        else:
            out.append({"role": role, "content": text})
    while out and out[0]["role"] != "user":
        out.pop(0)
    if not out or out[-1]["role"] != "user":
        raise CoachError("The conversation must end with a message from you.")
    return out


def _http_error(e):
    try:
        body = json.loads(e.read().decode("utf-8", "replace"))
        err = body.get("error")
        msg = err.get("message") if isinstance(err, dict) else err
        kind = err.get("type") if isinstance(err, dict) else ""
        return "%s%s" % ((kind + ": ") if kind else "", msg or e.reason)
    except Exception:
        return "HTTP %s %s" % (e.code, e.reason)


def _sse_lines(resp):
    for raw in resp:
        yield raw.decode("utf-8", "replace").rstrip("\r\n")


def stream(cfg, system, messages):
    """Yields text chunks. Raises CoachError with a readable message on failure."""
    p = cfg["provider"]
    if p == "mock":
        yield from _mock(system, messages)
        return
    try:
        if p == "anthropic":
            base = os.environ.get("HEIST_ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
            body = {"model": cfg["model"], "max_tokens": MAX_TOKENS, "system": system, "messages": messages, "stream": True}
            req = urllib.request.Request(base + "/v1/messages", data=json.dumps(body).encode(), method="POST", headers={
                "content-type": "application/json", "x-api-key": os.environ.get("ANTHROPIC_API_KEY", "").strip(),
                "anthropic-version": ANTHROPIC_VERSION})
            with urllib.request.urlopen(req, timeout=180) as resp:
                for line in _sse_lines(resp):
                    if not line.startswith("data:"):
                        continue
                    d = json.loads(line[5:].strip() or "{}")
                    t = d.get("type")
                    if t == "content_block_delta" and d.get("delta", {}).get("type") == "text_delta":
                        yield d["delta"]["text"]
                    elif t == "error":
                        e = d.get("error", {})
                        raise CoachError("%s: %s" % (e.get("type", "error"), e.get("message", "")))
                    elif t == "message_stop":
                        return
        elif p == "openai":
            base = os.environ.get("HEIST_AI_BASE_URL", "").rstrip("/")
            key = os.environ.get("HEIST_AI_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
            body = {"model": cfg["model"], "max_tokens": MAX_TOKENS, "stream": True,
                    "messages": [{"role": "system", "content": system}] + messages}
            headers = {"content-type": "application/json"}
            if key:
                headers["authorization"] = "Bearer " + key
            req = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(), method="POST", headers=headers)
            with urllib.request.urlopen(req, timeout=300) as resp:
                for line in _sse_lines(resp):
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        return
                    d = json.loads(data or "{}")
                    if d.get("error"):
                        raise CoachError(str(d["error"].get("message", d["error"]) if isinstance(d["error"], dict) else d["error"]))
                    for ch in d.get("choices") or []:
                        txt = (ch.get("delta") or {}).get("content")
                        if txt:
                            yield txt
        else:
            raise CoachError("The AI coach isn't configured.")
    except urllib.error.HTTPError as e:
        raise CoachError(_http_error(e))
    except urllib.error.URLError as e:
        raise CoachError("Can't reach the model server: %s" % e.reason)
    except TimeoutError:
        raise CoachError("The model took too long to answer.")


def _mock(system, messages):
    canned = os.environ.get("HEIST_AI_MOCK_FILE")
    if canned and os.path.exists(canned):
        text = open(canned, encoding="utf-8").read()
        for i in range(0, len(text), 12):
            time.sleep(0.005)
            yield text[i:i + 12]
        return
    ctx = system.split("=== LATEST RUN ===")[-1].strip().splitlines()
    last = messages[-1]["content"]
    text = ("**Verdict:** mock coach online. You said: \"%s\"\n\n**What works:**\n- The server sent me your code and results.\n\n"
            "**Latest run:** %s\n\n```python\nprint('tiny hint')\n```\n\n**Next move:** set `ANTHROPIC_API_KEY` for real feedback."
            % (last[:80], ctx[0] if ctx else "none"))
    for i in range(0, len(text), 12):
        time.sleep(0.01)
        yield text[i:i + 12]
