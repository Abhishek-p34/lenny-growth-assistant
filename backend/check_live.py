"""Exercise an already running local stack. Creates a new session and two artifacts."""
import re
import time
import requests

BASE = "http://127.0.0.1:8000"
QUESTION = "How do founders find product market fit through customer discovery?"


def fetch(path, body=None, timeout=15):
    response = requests.request("GET" if body is None else "POST", BASE+path, json=body, timeout=timeout)
    response.raise_for_status()
    return response.json()


def compare_search():
    # Warm up before comparing. Both modes run the same exact vector search.
    results = []
    for label, fast in [("warmup", True), ("full", False), ("chat", True)]:
        start = time.monotonic()
        rows = fetch("/api/rag/search", dict(query=QUESTION, top_k=5, fast=fast), 240)["results"]
        assert len(rows) == 5 and all(r["chunk_id"] and r["content"] for r in rows)
        print(label, round(time.monotonic()-start, 2), "s", [r["chunk_id"] for r in rows], flush=True)
        results.append(rows)
    return {(r["episode_title"], r["source_url"]) for r in results[-1]}


def run():
    health = fetch("/health")
    if health["pi"]["provider"] != "ollama":
        raise RuntimeError("Local Ollama required")
    sid = fetch("/api/sessions/", {"display_name": "Local benchmark"})["session_id"]
    path = f"/api/sessions/{sid}/messages"
    print("session", sid, flush=True)
    sources = compare_search()
    start = time.monotonic()
    chat = fetch(path, dict(role="user", content=QUESTION), 625)["assistant_message"]["content"]
    print("chat seconds", round(time.monotonic()-start, 2), "chars", len(chat),
          "quotes fallback", chat.startswith("Here are the closest"), flush=True)
    links = set(re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", chat))
    assert links and links <= sources, "Chat needs a retrieved source"
    for kind in ("html", "markdown"):
        started = time.monotonic()
        request = dict(role="user", format=kind, content="Turn the advice into a short checklist with two actions. Use fewer than 60 words.")
        job = fetch(path, request)
        last = None
        while time.monotonic()-started < 5400:
            state = fetch(job["status_url"])
            if state["stage"] != last:
                last = state["stage"]
                print(kind, last, round(time.monotonic()-started, 2), flush=True)
            if state["status"] in ("completed", "failed"):
                break
            time.sleep(3)
        assert state["status"] == "completed", state.get("error")
        text = state["answer"]
        assert fetch(path)["messages"][-1]["content"] == text
        if kind == "html":
            assert "<body" in text.lower() and "</body>" in text.lower()
            assert re.search(r"<style|style\s*=", text, re.I)
            assert not re.search(r"<(?:script|iframe|form)\b|\son\w+\s*=", text, re.I)
        else:
            assert links <= set(re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", text))
        print("Verified", kind, len(text), "characters", flush=True)
    assert len(fetch(path)["messages"]) == 6


if __name__ == "__main__":
    run()
