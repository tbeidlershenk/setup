#!/bin/sh
''':'
# Launcher: sh runs these lines, Python sees them as a string. Runs this file with the first
# Python 3.11+ found, skipping stubs (Microsoft Store) and old versions (macOS's own python3).
for py in python3 python py; do
  if "$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
    exec "$py" "$0" "$@"
  fi
done
echo "Error: Python 3.11 or newer not found on PATH." >&2
exit 127
'''
"""Fetch an SSH private key from a Bitwarden vault item and write it to a file.

Usage:
    bw-ssh-key

Requires the Bitwarden CLI (`bw`) installed and on PATH. The script owns the
full `bw` session lifecycle itself: it runs `bw login --raw`, which prompts
natively for the master password (and a 2FA code, if enabled) via bw's own
interactive "?"-prefixed prompts, then fetches the hardcoded item, writes
its native `sshKey.privateKey` (falling back to its `notes` field) to the
hardcoded path, and always logs out afterward. No
`.env` file or pre-existing session variable is needed on the host. Takes
no CLI arguments.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

EMAIL = "tbeidlershenk@gmail.com"
ITEM = "Forge SSH key"
OUT_PATH = Path("~/.ssh/forge_id_ed25519").expanduser()
SSH_COPY_TARGET = "tbeidlershenk@forge"

# Run on SSH_COPY_TARGET when ssh-copy-id isn't available (e.g. Windows).
# Reads one public key line from stdin and appends it to authorized_keys
# only if its "type base64" part isn't already there, like ssh-copy-id.
REMOTE_INSTALL_CMD = (
    "umask 077 && mkdir -p ~/.ssh && chmod 700 ~/.ssh"
    " && touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
    " && IFS= read -r key"
    " && blob=$(printf '%s' \"$key\" | cut -d' ' -f1,2)"
    " && { grep -qF \"$blob\" ~/.ssh/authorized_keys"
    " || { if [ -n \"$(tail -c1 ~/.ssh/authorized_keys)\" ]; then echo; fi"
    "; printf '%s\\n' \"$key\"; } >> ~/.ssh/authorized_keys; }"
)


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    # No CLI arguments to parse; this parser exists only so `--help` prints
    # usage cleanly instead of being silently ignored.
    parser = argparse.ArgumentParser(
        description=f"Fetch the SSH private key from the Bitwarden item "
        f"'{ITEM}' and write it to {OUT_PATH}."
    )
    parser.parse_args()

    try:
        # `bw login --raw` prints only the session key to stdout on success,
        # so only stdout is captured here -- stdin/stderr stay fully
        # inherited so bw's own native interactive prompts (master password,
        # and a 2FA code if/when enabled) reach the real terminal directly,
        # exactly as the user already sees them.
        try:
            login_result = subprocess.run(
                ["bw", "login", EMAIL, "--raw"],
                stdout=subprocess.PIPE,
                text=True,
            )
        except FileNotFoundError:
            fail("Bitwarden CLI (`bw`) not found on PATH. Install it and try again.")
            return

        session = (login_result.stdout or "").strip()
        if login_result.returncode != 0 or not session:
            fail("`bw login` failed (see output above).")
            return

        result = subprocess.run(
            ["bw", "get", "item", ITEM, "--session", session],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            fail(f"`bw get item` failed: {result.stderr.strip()}")
            return

        try:
            item = json.loads(result.stdout)
        except json.JSONDecodeError:
            fail("Could not parse `bw get item` output as JSON.")
            return

        private_key_text = (item.get("sshKey") or {}).get("privateKey")
        if not private_key_text:
            private_key_text = item.get("notes")
        if not private_key_text:
            fail(
                f"Item '{ITEM}' has no SSH key (sshKey.privateKey) and no "
                f"content in its notes field."
            )
            return

        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        # OpenSSH can't parse a key with CRLF line endings or no trailing
        # newline ("error in libcrypto"), so normalize to LF + final
        # newline and write with newline="\n" so Windows doesn't
        # translate it back to CRLF.
        private_key_text = "\n".join(private_key_text.splitlines()) + "\n"
        OUT_PATH.write_text(private_key_text, newline="\n")

        if os.name == "posix":
            os.chmod(OUT_PATH, 0o600)

        print(f"Wrote SSH key to {OUT_PATH}")

        # Take the public key from the Bitwarden item (or derive it) and
        # install it on the home server. Same error model as the rest of
        # this script: silent on success, a clean error and non-zero exit on
        # failure (see Decision log -- this used to be a non-fatal warning).
        try:
            pub_key = ((item.get("sshKey") or {}).get("publicKey") or "").strip()
            if not pub_key:
                # Notes-only items carry no publicKey; derive it instead.
                try:
                    keygen_result = subprocess.run(
                        ["ssh-keygen", "-y", "-f", str(OUT_PATH)],
                        capture_output=True,
                        text=True,
                    )
                except FileNotFoundError:
                    fail(
                        "ssh-keygen not found on PATH; could not derive the "
                        "public key."
                    )
                    return

                pub_key = (keygen_result.stdout or "").strip()
                if keygen_result.returncode != 0 or not pub_key:
                    fail(
                        "ssh-keygen failed to derive the public key: "
                        f"{keygen_result.stderr.strip()}"
                    )
                    return

            pub_path = OUT_PATH.with_name(OUT_PATH.name + ".pub")
            pub_path.write_text(pub_key + "\n", newline="\n")
            if os.name == "posix":
                os.chmod(pub_path, 0o644)

            if shutil.which("ssh-copy-id"):
                tool = "ssh-copy-id"
                # -i only picks the key to copy; IdentityFile also offers
                # the new private key for auth (it's not a default ssh
                # identity name), alongside the user's usual keys.
                cmd = [
                    "ssh-copy-id", "-i", str(pub_path),
                    "-o", f"IdentityFile={OUT_PATH}", SSH_COPY_TARGET,
                ]
                stdin_bytes = None
            else:
                # Windows OpenSSH ships no ssh-copy-id: do the same
                # idempotent append over plain ssh, key on stdin. ssh reads
                # passwords and host-key answers from the console/tty, not
                # stdin, so its prompts still work.
                tool = "ssh"
                # -i offers the new private key for auth (it's not a
                # default ssh identity name) in addition to the defaults.
                cmd = ["ssh", "-i", str(OUT_PATH), SSH_COPY_TARGET, REMOTE_INSTALL_CMD]
                # Bytes, not text=True: text mode would turn "\n" into
                # "\r\n" on Windows.
                stdin_bytes = (pub_key + "\n").encode()

            try:
                copy_result = subprocess.run(
                    cmd, input=stdin_bytes, capture_output=True
                )
            except FileNotFoundError:
                fail(
                    f"{tool} not found on PATH; could not install the "
                    f"key on {SSH_COPY_TARGET}."
                )
                return

            if copy_result.returncode != 0:
                stderr = (copy_result.stderr or b"").decode(errors="replace")
                fail(f"{tool} to {SSH_COPY_TARGET} failed: {stderr.strip()}")
                return
        except Exception as exc:
            fail(f"Unexpected error while installing the public key: {exc}")
            return
    finally:
        # Best-effort: never let a logout failure mask an earlier error.
        try:
            subprocess.run(["bw", "logout"], capture_output=True)
        except Exception:
            pass


if __name__ == "__main__":
    main()
