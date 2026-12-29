# Reviewer checklist

Run the commands in [README](../README.md) from a fresh copy. This is a trusted single-operator development deployment. Conversation IDs do not provide authorization.

## Evidence to inspect

| Requirement | Where to look | Limitation |
| --- | --- | --- |
| FastAPI and persistent conversations | backend/app/api, backend/app/models, backend/tests/test_jobs.py | Browser sidebar entries are local. |
| Pi and configuration | pi-agent/index.js, .env.example | Cloud configuration tested with fixtures only. Paid access must be checked separately. |
| Transcript grounding | backend/ingest_embeddings.py, backend/app/rag, backend/check_rag.py | URL and title identity do not imply support. Review the passage. |
| Writing skill | pi-agent/skills/ship30/skill.md, backend/check_essay.py | The writer can undershoot or overrun. Citations are heuristic. |
| Long work | backend/app/jobs.py and worker.py | Expired attempts require explicit retry. |
| Documents | frontend/app.js, tests/browser.mjs, backend/check_live.py | HTML is static and isolated. Scripts are disabled. |
| Product decisions | PRD.md, design.md, architecture.md | No public multi-user deployment is intended. |
| Operation and test evidence | README.md, agent_transcripts/implementation.md | The implementation log summarizes runs, failures and corrections. |

## Editorial check

Three live Ollama drafts persisted in the native app. None passed editorial review. Session 53 mixed up speakers, session 54 included an unsupported hiring threshold, and session 55 repeated material and drew a distinction the passage did not establish. Session 55 had ten links matching two episode titles and URLs. The final repetition and contrast checks were tested offline. A fresh long-form run with these checks enabled still needs review before using an automatic draft in the demo.

Use the [editorial reference](editorial-reference.md) to compare drafts. It was written separately for review and is never injected into generation. Its podcast sources are Jen Abel at about 00:01 and 00:07, Jeanne DeWitt Grosser at 00:54 and Pete Kazanjy at 00:13. The hypothetical and exercises in that example are editorial applications. The guest summaries are paraphrases.

Read the first paragraph aloud. Would a founder know what decision the essay will help them make? Scan the headings for a progression and ensure that new sections appear before the ending. Check each attributed claim against the cited guest's passage. Reject unsupported numbers, invented credentials, speaker swaps, repeated filler, leftover source tokens and a conclusion that promises an outcome the guest never established. If the draft fails, keep the original result for diagnosis and clearly mark any edited copy.

## Sharing an academic demo

- Review the exact files planned for publication. Never include private environment files, database dumps, generated test conversations, caches or source backups.
- Confirm a new user can reach the transcript repository and obtain the models. Verify the active provider and the number of indexed episodes before the [walkthrough](demo.md).
- Keep private conversations out of demos. Use an isolated database, restrict access to the app and check that PostgreSQL, Pi and Ollama are unreachable from the public internet.

## Isolated deployment test

An extracted source copy ran on port 18154 using a separate PostgreSQL volume. Three local transcript files were provided in the documented episode folders. A temporary Compose override mounted the existing MiniLM and cross-encoder caches read-only and enabled offline mode. The containers built and started with a host Ollama service. The importer created 208 embedded chunks from Jen Abel, Todd Jackson and Rahul Vohra. A second run skipped all three episodes, leaving 208. A founder-led sales query returned three passages from the Jen Abel episode and a greeting persisted through the API. The verification containers were stopped. The original populated database remained separate.

This check used cached dependencies and local source files. It did not exercise first-time downloads, full-corpus ingestion, cloud inference or a complete long-form run inside Docker. For a full long-form test, use the running app command in README.md. PostgreSQL in the original native setup also reported a collation version mismatch. Resolve that in a backed-up maintenance window, independently of the demo volume.
