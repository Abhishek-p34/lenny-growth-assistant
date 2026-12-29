"""Read-only checks for a stored essay in a running local stack, or submit a new test."""
import argparse
import re
import time

from check_live import fetch


def run(job_id, topic):
    if topic:
        if fetch("/health")["pi"]["provider"] != "ollama":
            raise RuntimeError("This smoke test requires local Ollama")
        sid = fetch("/api/sessions/", {"display_name": "Essay review"})["session_id"]
        started = time.monotonic()
        data = fetch(f"/api/sessions/{sid}/messages",
                     dict(role="user", content=topic, format="essay"))
        job_id = data["job_id"]
        print("Submitted", job_id, "session", sid, "seconds", round(time.monotonic()-started, 3), flush=True)
    path = f"/api/jobs/{job_id}"
    prior = None
    deadline = time.monotonic()+5500
    while time.monotonic() < deadline:
        state = fetch(path)
        if state["stage"] != prior:
            prior = state["stage"]
            print(prior, flush=True)
        if state["status"] in ("completed", "failed"):
            break
        time.sleep(5)
    assert state["status"] == "completed", state.get("error") or "Polling expired"
    text = state["answer"]
    sid = state["session_id"]
    assert fetch(path)["answer"] == text
    history = fetch(f"/api/sessions/{sid}/messages")["messages"]
    assert [m["content"] for m in history if m["message_id"] == state["result_message_id"]
            and m["role"] == "assistant"] == [text]
    refs = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
    links = refs.findall(text)
    plain = refs.sub("", text)
    words = re.findall(r"[^\W_]+(?:['\u2019-][^\W_]+)*", plain)
    headings = re.findall(r"^##\s+(.+)$", plain, re.M)
    blocks = [p.strip().casefold() for p in plain.split("\n\n") if len(p.strip()) > 80]
    print(dict(session=sid, words=len(words), target=1200<=len(words)<=1300,
               citations=len(links), episodes=len({url for _,url in links}),
               subheads=len(headings), duplicates=len(blocks)-len(set(blocks))))
    assert links and not re.search(r"\bSOURCE[ _-]*\d+", text, re.I), "Missing citations or unresolved markers"
    assert len(blocks) == len(set(blocks))
    assert headings, "Missing Markdown subheads"
    if topic:
        hits = fetch("/api/rag/search", dict(query=topic, top_k=10), 200)["results"]
        assert set(links) <= {(x["episode_title"], x["source_url"]) for x in hits}
        print("Citation titles and URLs match replayed retrieval. Review claims manually.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--job", help="Read an existing job without submitting anything")
    mode.add_argument("--topic", help="Submit a plain topic to the local stack")
    args = parser.parse_args()
    run(args.job, args.topic)
