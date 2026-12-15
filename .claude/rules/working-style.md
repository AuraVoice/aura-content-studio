# Working style

Carried from `CLAUDE.md` (Working style) and the user's global instructions.

## Approvals
- Claude renders videos itself: once `studio.py check` passes and the stills look right, run
  `studio.py render <slug>` (in the background, output to a log), then `studio.py review`, and
  open the MP4 for the user. Never hand the render command to the user (owner, 2026-12-10).
- The user runs `npm run dev`, `npm run build` and deploys. Ask before any other long-running
  or launching command. Fast silent checks (`npm run typecheck`, `npm run lint`, `npm test`)
  are fine to run directly.
- Never commit, push, deploy or publish without the user asking in the current message. Never
  push to GitHub; advise the user to push.
- Before deleting a file, dropping generated assets, or removing a dependency, say what it
  affects first.
- Only change what was asked. Mention other issues at the end instead of touching them.
- End a task with a brief status: what changed, what was left untouched, what needs attention.

## Tests
- Test policy: normal. Run `npm run lint`, `npm run typecheck` and `npm test` before handing off
  app changes (AGENTS.md, Commands).

## Commits
- No AI agent name as co-author.
- Log in `lessons-learnt.txt` only when a real problem was overcome (problem, issue, solution,
  justification, date). Routine feature work is not a lesson.

## Shell and style
- The user runs PowerShell only: every command handed over uses PowerShell syntax.
- Never use the em dash character anywhere: UI copy, code, comments, docs, replies.
- Plain human phrasing, not AI-sounding wording. Explain plans with examples and user data flow.
- Ask for approval in direct, short English: a numbered list of what will change, then one yes/no question.
- Never ship the default OS scrollbar; portal into `.db-app`, never `document.body` (CLAUDE.md).
  CLAUDE.md names a `.db-app *::-webkit-scrollbar` rule in `dashboard.css`, but no such rule
  exists in `src/` as of 2026-11-23 (see IN-FLIGHT-AUDIT.md).
- Read `DESIGN.md` before any visual decision.
- No Indian names in marketing output (aura-promo-video skill).
