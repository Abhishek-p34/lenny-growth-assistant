# Demo guide

## Prepare the academic demo

Run a populated stack on localhost. Confirm the provider badge shows Ollama, run "ollama ps" during inference and verify /health. Pre-generate and read one essay and both documents in the demo browser. Hide terminals containing secrets, private chat names and notifications. Show the real waiting state and identify previously generated material.

## Suggested 2 minute 30 second walkthrough

| Time | Show | Suggested narration |
| --- | --- | --- |
| 0:00 to 0:20 | Empty chat and local model badge | A founder has a sales call tomorrow. Listening to hours of interviews tonight is unrealistic. I built this assistant to find a useful angle and trace it back to the guest. |
| 0:20 to 0:50 | Ask how founders can learn from early sales calls. Show Ollama running and open a source from a completed answer. | The backend retrieves transcript passages and reranks them. A numbered link takes me back to the episode. I still read the source before acting on an important claim. |
| 0:50 to 1:15 | Choose Ship 30 essay, enter a topic, submit and refresh. Switch chats. | The browser gets a job ID immediately. PostgreSQL tracks progress and a separate worker calls Pi. I can change chats and return without losing the draft. |
| 1:15 to 1:45 | Open the pre-generated essay. Show the hook, source cards, final action and download. | This is a draft I prepared earlier on this machine. The writer can add two sections if needed. I prefer a shorter draft over padding an argument without evidence. |
| 1:45 to 2:10 | Show Markdown and static HTML checklists side by side with the chat. | I can reuse an answer as a document. The HTML preview runs in a sandbox with scripts disabled. |
| 2:10 to 2:30 | Architecture diagram or README | Local inference keeps data here but can be slow. Chat searches a smaller candidate set. Essays get a wider search. The next improvement is a human-reviewed grounding benchmark. |
