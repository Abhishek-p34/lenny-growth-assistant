# Architecture

~~~mermaid
flowchart LR
  Browser -->|chat, job, history| API[FastAPI]
  API -->|ordinary question| Pi[Pi Coding Agent]
  API <-->|sessions, messages, jobs| DB[(PostgreSQL + pgvector)]
  Worker <-->|claim and publish| DB
  Worker -->|generation| Pi
  Pi -->|NDJSON stages and result| Worker
  Pi -->|search| API
  API -->|cosine search| DB
  Pi -->|selected by environment| Model[Ollama or Anthropic]
  Import[Transcript importer] -->|384-dimensional vectors| DB
~~~

FastAPI serves frontend/ and /docs on port 8000. POST /api/sessions/ creates an integer conversation. GET /api/sessions/{id}/messages returns messages in insertion order. POST to that path with {"role":"user","content":"...","format":"chat"} returns the user and assistant messages, provider and model. Eight earlier messages, capped at 8000 characters each, supply context. The synchronous chat budget is 600 seconds. Browser storage holds conversation IDs. IDs are references visible to any local caller.

Explicit essay, markdown and html formats and recognized Ship 30 prompts enqueue work. The user message and UUID job commit together. HTTP 202 supplies status_url. GET /api/jobs/{uuid} includes status, stage, error and completed answer. GET /api/sessions/{id}/jobs lists job references. POST /api/jobs/{uuid}/retry conditionally requeues failed work and reuses the user message.

A worker claims a queued PostgreSQL row with FOR UPDATE SKIP LOCKED. It releases the transaction before calling Pi /generate on port 9000. NDJSON stage events update the row. A per-attempt token fences stale writers. A final locked transaction inserts the answer and records its ID atomically. Polling never generates text. Queued jobs survive restarts. Lost running attempts require expiry and manual retry. A disconnected Pi call may keep consuming compute. Separate submissions can create distinct jobs. Run one worker on small hardware. No queue health probe yet.

An optional display_name on session creation is stored separately and grants no privileges. Tables include session_metadata, sessions, messages, generation_jobs and transcript_chunks. create_tables.py uses create_all for missing tables. Changes to existing columns need explicit migrations. No destructive migration runs at startup.

The importer reads YAML front matter and slices 1500 characters with 200 overlap. all-MiniLM-L6-v2 produces normalized 384-dimensional vectors. POST /api/rag/search accepts query and top_k from 1 to 10. Exact cosine ordering over non-null vectors selects max(50, 10 times top_k) candidates by default. Chat opts into fast mode with max(15, 3 times top_k). A MiniLM cross-encoder reranks them and reciprocal rank fusion combines rankings. No approximate vector index. Responses carry database ID, chunk index, guest, title, date, URL and passage.

Simple greetings and thanks get direct replies. For other chat turns Pi invokes the transcript search tool before drafting. Chat focuses each passage on a contiguous window of up to 660 characters around its closest sentence. It limits the requested model output to 384 tokens and checks each sentence in a generated line for overlap with the same cited episode. Multi-source lines and weak matches are dropped. It falls back to matching transcript sentences when synthesis fails validation or exceeds its model budget. A short answer may omit context or nuance. This remains heuristic.

Pi caches up to 32 nonempty chat searches in process memory for two minutes, keyed by exact query and search settings. This temporarily retains search text and public transcript rows across sessions. Generated answers are never shared by this cache. Restart Pi after an import for immediate freshness. Essays bypass the cache. Essays request ten hits and use up to two excerpts each from five episodes. The skill and prompt request source markers. Length excludes markers and Markdown source links but includes headings. If the draft is below 1,180 words, the writer may insert up to two distinct sections before the closing section. It sends a compact outline on later passes and stops when little usable material is added. The model receives a limited window of about 5,900 transcript characters in total. Logs include job ID, evidence IDs, stage timing, word count and coverage. Exact repeated blocks are suppressed. A draft containing six or more substantial paragraphs needs at least two of them linked to retrieved material, possibly to the same episode. This is a minimum quality check. The source links and saved text persist. The precise excerpt selection is currently traceable via logs and the transcript table, not stored as a versioned snapshot. Output length can differ from the target. Citation handling maps retrieved URLs to exact titles and uses a lexical heuristic within excerpts. Unknown URLs and unverifiable essays can fail. Uncited paragraphs may remain. Metadata identity and token overlap cannot establish semantic support. Rerunning retrieval after data changes may yield different evidence.

Document generation uses the latest non-HTML assistant answer in the bounded history. Markdown preserves source links. HTML receives escaped source titles. These credit the conversation and do not verify the generated document's claims. The viewer constructs Markdown nodes with textContent and HTTP(S) links. HTML uses a sandbox without permissions and a restrictive srcdoc CSP allowing inline CSS only. No JavaScript, same-origin privileges, forms or app storage. Static output can still misrepresent facts. Never place secrets in prompts.

Writing sessions disable Pi workspace context and use a neutral working directory and a dedicated writing prompt. Static HTML fragments are wrapped in a styled body after generation. Topic drift checks use lexical overlap and simple qualifier rules. A rejected off-topic local document may be rewritten once. No cloud rewrite runs automatically. Do not treat these checks as proof of factual correctness.

GET /api/rag/status reports total chunks, embedded chunks and distinct linked episodes with embeddings. A healthy database can still have an empty corpus. This diagnostic runs an aggregate query, so use it on demand.

## Essay generation and review

A self-contained topic takes precedence over chat history. For a request to turn a prior discussion into an essay, Pi forms the search query from recent user and assistant context and retrieves fresh evidence. Each expansion focuses on a single numbered source. The application derives links from retrieval metadata, normalizes common marker forms and headings, and drops some risky attributions, numeric claims without matching evidence and duplicate blocks. These filters are conservative text checks. They can remove good material, leave rough transitions and miss unsupported advice. No numerical score here is a probability that the essay is true.

For a specific run, find the job UUID in the Pi logs. The search line lists returned chunk IDs. The final summary lists the subset used in the prompt. Use the transcript table to inspect the contents for that database. A re-import can assign different row IDs, so compare episode URL and chunk index across databases. To assess quality, use the manual review in docs/readiness.md as well as the automated test.
