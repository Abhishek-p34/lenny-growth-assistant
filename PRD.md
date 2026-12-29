# Discovery brief
Product managers and founders need to turn podcast advice into decisions and reusable writing without searching hours of audio. Target under two seconds for 95% of local essay submissions with warm services and exactly one saved answer per successful job. Check elapsed submission time and count saved answers after refresh.

Assume a trusted single operator with multiple conversations. Start a chat, ask for evidence, request an essay, then preview a document. Accept when chats remain independent, citations open retrieved episodes, failures permit retry and previews cannot execute scripts. Prioritize durable generation, evidence checks, timing, viewer and reproducible deployment in that order.

Exclude public multi-tenant access until authentication and ownership checks exist. Local inference trades speed for privacy. Cloud inference exposes excerpts and incurs cost. Require human review for unsupported claims and disable active HTML to limit data leakage.

## What success looks like

| Task | Acceptance check | Remaining risk |
| --- | --- | --- |
| Decide what to ask in a customer interview | An answer leads to a retrievable episode and a relevant passage. A reviewer inspects the match. | A fluent paraphrase can change meaning. |
| Continue work later | Refresh while generating and reopen the chat. The successful result appears exactly once. A second chat has its own history. | A local browser profile knows only its own sidebar entries. |
| Draft an essay | Aim for 1,200 to 1,300 words including headings, excluding citation labels. Check the hook, narrative, specific next action, meaningful subheads and evidence behind each factual statement. | The model may undershoot. Publish only after review. |
| Reuse the answer | Request a checklist in Markdown or static HTML. Verify the title and advice against the source answer. Copy or download from the viewer. | Active code and arbitrary embedded media are excluded for safety. |
| Operate without paid keys | Run Ollama and the worker locally. Check /health, submit a chat and poll an essay through a refresh. | Available memory and CPU contention determine latency. |

## Delivery plan

1. Establish session isolation, persistence and retrieval with source metadata.
2. Move long writing jobs out of the request lifecycle and expose progress and retry.
3. Add a focused writing skill, bounded drafting and explicit coverage checks.
4. Test document isolation, deployment from the source package and the local demo.
5. Before broader use, add authenticated ownership, evaluate grounding against human-labeled examples and measure submission latency across many jobs. A single smoke test cannot establish the p95 target.
