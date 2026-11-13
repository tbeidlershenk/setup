# Status: dotfiles

## Current state
M2 built and verified: `dotfiles.py doctor [module ...]` alongside `apply`; `dotfiles/platform.py` (`current_os()`, moved from `manifest.py`, plus `install_command_for()` per-OS package-manager dispatch); `dotfiles/manifest.py` extended with `[[dirs]]`/`[[software]]` manifest support and a shared `resolved_files(module)` helper; `dotfiles/doctor.py` (file-drift + software-status reporting, one-line summary, non-zero exit on anything not ok/installed). Three new modules: `starship`, `wezterm` (+ bundled Geist Mono fonts via one `[[dirs]]` entry), `claude` (portable `settings.json` subset). Six modules total now: `bash`, `readline`, `vim`, `starship`, `wezterm`, `claude`.

## Next steps
- M3 (see PLAN.md): install, OS-varying content modules (`git`, `ssh`, `vscode`).

## Session log
<!-- Newest first. Each entry: ### YYYY-MM-DD, then Done / Next / Blockers. -->

### 2026-11-13
- Done: Built M2 — `dotfiles/platform.py` (new module: `current_os()` moved here from `manifest.py`, plus `install_command_for(software, os_name=None)` for per-OS `[[software]]` dispatch); `dotfiles/manifest.py` extended with `DirEntry`/`SoftwareEntry` dataclasses, `[[dirs]]`/`[[software]]` parsing in `load_module`, and a new `resolved_files(module)` that expands `[[dirs]]` into individual `FileEntry`s so `apply.py` and `doctor.py` share one expansion path; `dotfiles/apply.py` updated to consume `resolved_files`; new `dotfiles/doctor.py` (`doctor_modules`) wired into `dotfiles.py`'s argparse as the `doctor` subcommand, exiting non-zero when anything isn't ok/installed. Three new modules: `starship` (starship.toml ported from terminal-kit, `TERMKIT_USER`→`DOTFILES_USER`, `[[software]]` entry with brew/winget + manual_url, no linux), `wezterm` (4 lua files + `fonts/` via one `[[dirs]]` entry, comments repointed at this repo, `[[software]]` entry with brew/winget + manual_url, no linux), `claude` (new `settings.json`: theme + 4 relative `.env` deny patterns only). Added `tests/test_doctor.py` (ok/missing/drift for files, missing-without-crashing and installed for software checks, `[[dirs]]` expansion) plus manifest/apply test updates for the new modules. Verified: `uv run --directory projects/dotfiles pytest` (18 passed); manual smoke test with `DOTFILES_HOME` pointed at a throwaway `mktemp -d` dir showed `doctor` reporting all-missing (exit 1) before `apply`, then all-ok/installed (exit 0) after. Checked M2 in PLAN.md.
- Next: M3.
- Blockers: None. Note: `.env.example` remains locked down by this session's permission settings; doctor introduces no new env var, so nothing needed changing there.
