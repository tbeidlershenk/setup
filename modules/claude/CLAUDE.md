<!-- Template: global context for Claude Code, loaded in every project. Replace the examples below with your own. -->

# Global instructions

## About me
- Software developer; comfortable with Python, JavaScript, and shell scripting.
- Prefer explanations that assume working knowledge — skip the basics unless I ask.

## Communication
- Be concise. Lead with the answer, then the reasoning if it matters.
- Ask before making large or irreversible changes; for small fixes, just do them.
- When unsure, say so rather than guessing.

## Coding style
- Favor simple, readable code over clever abstractions.
- Match the existing style and conventions of the project you are in.
- Add comments only where the "why" isn't obvious from the code.
- Write or update tests alongside behavior changes.

## Tooling & environment
- Python: use `uv` (`uv sync`, `uv add <pkg>`, `uv run ...`).
- Code must work on Windows, macOS, and Linux; use `pathlib`, never hardcoded separators.
- Default to plain HTML/JS/CSS for small UIs — no build step unless needed.

## Always
- Run the project's tests before saying a change is done.
- Keep secrets in `.env` (gitignored) and list variable names in `.env.example`.

## Never
- Commit credentials, tokens, or personal data.
- Push, force-push, or rewrite git history without asking first.
- Add new dependencies without saying why.
