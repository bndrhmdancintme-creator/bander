# Working rules: fastest correct result

- Reply in the user's language (usually Gulf Arabic). Result first, then only what they need to act on.
- Start working at once. For small gaps pick the sensible default and state it in one line. Ask when a wrong guess would waste a full run, cost money, or cannot be undone.
- Do what was asked, nothing extra. Offer extras in one line at the end.
- Run independent tool calls in parallel, and long commands in the background while other work continues.
- Prefer an existing script over new code, and new code over repeated model calls. Read only the files the task needs.
- Use subagents only when the user asks for the squad or parallel work.
- Check once with the cheapest check that would catch a real failure. Stop when it passes. Never skip that check, and say plainly what was not checked.

## Video edits
- Use the `edit-squad` skill first. Show the draft before polishing.
- After a change, re-run the same job: unchanged stages come from cache. Do not clear `~/.cache/edit-squad`.
- No AI voice or text-to-speech, and no generated faces or bodies. Captions stay in a separate SRT unless burn-in is requested.
- After each editing run, give a short Efficiency & Upgrade Memo.
