# Lenny Growth Assistant

An academic project exploring how retrieval-augmented generation can help founders apply advice from Lenny's Podcast. Ask a growth question, inspect the cited episodes, then turn the conversation into an essay, a Markdown checklist or a static HTML document.

FastAPI serves the browser. PostgreSQL with pgvector stores transcript embeddings, messages and background jobs. A separate worker runs long writing tasks through Pi with Ollama or Anthropic. You can refresh the browser during generation and return to the saved draft.

**Example question** — How can a founder distinguish polite interest from real buying intent during a first sales call?

See the [architecture diagram](architecture.md), [product brief](PRD.md), [design and UI checks](design.md) and [implementation log](agent_transcripts/implementation.md).

For a fresh checkout, start with [Compose deployment](#fresh-compose-deployment). See the [demo guide](docs/demo.md) for a two-minute walkthrough and the [verification record](docs/readiness.md) for known limitations. This repository contains the source code. Obtain transcripts separately from [ChatPRD's transcript collection](https://github.com/ChatPRD/lennys-podcast-transcripts) and review the source terms before reuse. Model weights, private conversations and credentials stay outside Git.

## Existing Windows setup

Use the repository root in PowerShell. Keep the original database and component .env files. Start Docker Desktop and Ollama. Check that the existing container is running with docker ps. If stopped, use docker start lenny-postgres. The original database listens on port 5433. The new Compose stack uses a different volume.

Run each block in a separate terminal starting at the project root. The schema command creates missing tables and enables vector when needed. Back up data before schema maintenance.

~~~powershell
cd backend
.\.venv\Scripts\python create_tables.py
.\.venv\Scripts\python -m uvicorn app.main:app
~~~

~~~powershell
cd pi-agent
npm.cmd start
~~~

~~~powershell
cd backend
.\.venv\Scripts\python -m app.worker
~~~

Open http://127.0.0.1:8000 or /docs. Open an existing conversation with /?session=40 on the original database. Stop each process with Ctrl+C. Fresh native installs need Python 3.12+, backend/requirements.txt, Node 24, npm ci inside pi-agent, and a pgvector database. Set DATABASE_URL in backend/.env to postgresql://USER:PASSWORD@127.0.0.1:5433/lenny_growth and PI_AGENT_URL to http://127.0.0.1:9000/generate. Set provider variables in pi-agent/.env. Native Ollama defaults to http://127.0.0.1:11434.

## Fresh Compose deployment

Install Docker Compose v2, Git and host Ollama. Use a recent Docker Desktop with host.docker.internal access. On Linux configure a host Ollama listener reachable only from the Docker network. Do not expose an unauthenticated model server publicly. Run from the root on a fresh copy. In PowerShell use Copy-Item .env.example .env or in a POSIX shell use cp .env.example .env. Choose a random alphanumeric database password before first startup. Keep it stable. Do not overwrite existing environment files.

~~~sh
ollama pull llama3.2:latest
git clone https://github.com/ChatPRD/lennys-podcast-transcripts data/transcripts
docker compose up --build -d
docker compose ps
docker compose exec api python ingest_embeddings.py --episodes jen-abel todd-jackson rahul-vohra
~~~

The stack starts before ingestion. This quick start indexes three episodes for a demo. Open http://127.0.0.1:8000/api/rag/status and verify that embedded chunks are present. The first question may download the reranker. For the full corpus run `docker compose exec api python ingest_embeddings.py` from the root. Existing episodes are skipped. If another app uses port 8000, set APP_PORT in the root .env file and use that port in your browser.
 Only ingest on a fresh database or to add new episodes. Expect substantial CPU time, disk space and initial downloads for PyTorch, MiniLM and the reranker. Confirm data/transcripts/episodes contains transcript.md files. Ingestion commits per episode and skips existing title and URL pairs. Edited episodes require reviewed refresh or a separate fresh volume. Never run concurrent imports. Stop with docker compose down, keeping named volumes. Compose uses project lenny-demo with private database and Pi ports. The native data stays separate.

## Operation

Use /health for DB schema and Pi/model configuration, docker compose logs -f api worker pi for job stages, and /docs for API details. A queued job needs a running worker. Interrupted running jobs expire after JOB_SECONDS (5400 by default) when a worker next scans. Retry only failed jobs. Avoid restarting a worker during generation. Ollama CPU inference can take many minutes. Check ollama ps for context and load. For offline native use with both model caches present, set HF_HUB_OFFLINE=1. If retrieval times out, check model downloads, free memory and RAG_TIMEOUT_MS. PASS_TIMEOUT_MS limits each writing call. Keep the worker budget above the sum of three passes and retrieval. Empty or unverifiable evidence can fail a job. Try a narrower topic.

For cloud mode set LLM_PROVIDER=anthropic, ANTHROPIC_API_KEY and a supported ANTHROPIC_MODEL in the relevant environment. Restart Pi or run docker compose up -d pi. Health checks configuration only for cloud. No automatic fallback. Cloud requests transmit conversation content and excerpts and may incur costs. Switch back to ollama for demo. Keep services on trusted loopback interfaces. No authentication or per-user access control.

## Verification

From backend with its virtual environment active run the following. The first two use temporary SQLite and fake model responses. The third reads the configured transcript database. Use the last command only with an already running app, worker, populated database and local Ollama. It creates a conversation and can take over 20 minutes. To inspect a saved result without running the model, use the --job option with the job UUID instead of --topic.

~~~sh
python -m unittest discover -s tests -v
python tests/integration.py
python check_rag.py
python check_essay.py --topic "how early stage founders can run founder-led sales calls, qualify prospects and handle objections"
~~~

From pi-agent run node --test grounding.test.js. From the root run node tests/browser.mjs with Edge installed or BROWSER_PATH pointing to Chromium. The browser test uses a local fixture server. See design.md for manual checks.

For a short demo show the local provider, ask about finding product-market fit, open a source, start Ship 30 and refresh. Switch to a previously completed essay, open the viewer, and explain the speed versus grounding trade-off. Review claims against transcripts before sharing.

### Local performance and document check

From backend with the virtual environment active, run `python check_live.py` against an already running local stack with an idle worker and an indexed corpus. It refuses cloud mode. It creates a conversation and requests a chat reply, HTML checklist and Markdown checklist. It times a warm full and fast retrieval, checks title and URL identity, and verifies the worker saved both documents. This can take several minutes on CPU. Compare the two retrieval timings with the returned chunk IDs, since reranking fewer candidates can change results. Review the text for factual accuracy separately. When RAM is limited, avoid starting several generations together.

### Essay review

The [writing skill](pi-agent/skills/ship30/skill.md) adapts the [Ship 30 for 30 writing guide](https://www.ship30for30.com/post/how-to-start-writing-online-the-ship-30-for-30-ultimate-guide). It makes the intended audience and benefit explicit, uses headings to outline the argument and varies paragraph length. The project targets 1,250 words. Retrieval supplies the facts. Neither the writing guide nor previous messages are evidence for a factual claim.

Use a fresh chat and select Ship 30 essay. Enter the topic directly. To reuse a chat answer, select Ship 30 essay and enter "Turn this into an essay". Open the result to inspect the length and sources. Check quotations and numerical claims against the episode before sharing.

Use the backend virtual environment for Python commands. The older standalone smoke_local.py helper starts its own worker and must only be used on an idle development queue with the other worker stopped. The separate legacy Claude experiment is outside the Pi test suite.
