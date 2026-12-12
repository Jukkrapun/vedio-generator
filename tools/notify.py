"""Phone notifications through a Telegram bot (user, 2026-12-12): the ops worker calls notify() when a publish job
fails, with the error screenshot when there is one.

Setup once:
    1. Telegram -> @BotFather -> /newbot -> copy the token into .env as TELEGRAM_BOT_TOKEN=...
    2. Open your new bot in Telegram and send it any message (e.g. "hi").
    3. python tools/notify.py --setup     # finds your chat id and writes TELEGRAM_CHAT_ID to .env
    4. python tools/notify.py --test      # sends a test message

Never prints the token. Does nothing (returns False) when the two .env keys are missing.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

try:  # use the Windows certificate store: TLS inspection on this PC re-signs api.telegram.org (seen 2026-12-12)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
TIMEOUT = 30


def _creds() -> tuple[str | None, str | None]:
    load_dotenv(ENV, override=True)
    return os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")


def _call(token: str, method: str, data: bytes | None = None, headers: dict | None = None) -> dict:
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read())


def notify(text: str, photo: Path | None = None) -> bool:
    """Send `text` (and optionally a screenshot) to the owner's Telegram. Never raises."""
    token, chat = _creds()
    if not token or not chat:
        return False
    try:
        if photo and photo.is_file():
            boundary = "----tonteesong" + os.urandom(8).hex()
            crlf = b"\r\n"
            body = b""
            for key, value in (("chat_id", chat), ("caption", text[:1000])):
                body += f"--{boundary}".encode() + crlf + f'Content-Disposition: form-data; name="{key}"'.encode() + crlf + crlf
                body += value.encode() + crlf
            body += f"--{boundary}".encode() + crlf
            body += f'Content-Disposition: form-data; name="photo"; filename="{photo.name}"'.encode() + crlf
            body += b"Content-Type: image/png" + crlf + crlf + photo.read_bytes() + crlf + f"--{boundary}--".encode() + crlf
            _call(token, "sendPhoto", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        else:
            _call(token, "sendMessage", urllib.parse.urlencode({"chat_id": chat, "text": text[:4000]}).encode())
        return True
    except Exception as exc:  # a broken notification must never break the worker
        print(f"notify failed: {exc.__class__.__name__}", file=sys.stderr)
        return False


def setup() -> None:
    token, _ = _creds()
    if not token:
        sys.exit("Put TELEGRAM_BOT_TOKEN=... in .env first (from @BotFather)")
    updates = _call(token, "getUpdates").get("result", [])
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "") for u in updates if "message" in u}
    if not chats:
        sys.exit("No messages yet - open your bot in Telegram, send it 'hi', then run --setup again")
    chat_id = list(chats)[-1]
    lines = [l for l in ENV.read_text(encoding="utf-8").splitlines() if not l.startswith("TELEGRAM_CHAT_ID=")]
    ENV.write_text("\n".join(lines + [f"TELEGRAM_CHAT_ID={chat_id}"]) + "\n", encoding="utf-8")
    print(f"TELEGRAM_CHAT_ID set for chat of {chats[chat_id] or chat_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.setup:
        return setup()
    if args.test:
        print("sent" if notify("✅ ตอนตีสอง ops: ทดสอบแจ้งเตือน Telegram ใช้งานได้") else "not sent - check .env keys")
        return
    parser.print_help()


if __name__ == "__main__":
    main()
