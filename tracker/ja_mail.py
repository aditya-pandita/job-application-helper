"""Action-item emails to your own Gmail, labelled JA_ActionItem.

Uses GMAIL_ADDRESS and GMAIL_APP_PASSWORD from the repo .env (never printed). Only ever sends to that same address.

  python3 ja_mail.py send "JA action: GLS - solve 2 CAPTCHAs" "body text"
  python3 ja_mail.py trash "JA action: GLS - solve 2 CAPTCHAs"
"""
from __future__ import annotations

import imaplib
import smtplib
import sys
import time
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / ".env"
LABEL = "JA_ActionItem"


def _creds() -> tuple[str, str]:
    vals: dict[str, str] = {}
    for line in ENV.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals["GMAIL_ADDRESS"], vals["GMAIL_APP_PASSWORD"].replace(" ", "")


def send(subject: str, body: str) -> None:
    addr, pw = _creds()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = addr, addr, subject
    msg["Message-ID"] = make_msgid()
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(addr, pw)
        s.send_message(msg)
    # label it: find it by Message-ID (Gmail takes a few seconds to index)
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(addr, pw)
    m.select('"[Gmail]/All Mail"')
    ids: list[bytes] = []
    for _ in range(10):
        _, data = m.search(None, "HEADER", "Message-ID", msg["Message-ID"])
        ids = data[0].split()
        if ids:
            break
        time.sleep(2)
    for i in ids:
        m.store(i, "+X-GM-LABELS", LABEL)
    m.logout()
    print(f"sent and labelled {LABEL}: {subject}" if ids else f"sent (label not applied yet): {subject}")


def trash(subject: str) -> None:
    addr, pw = _creds()
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(addr, pw)
    m.select('"[Gmail]/All Mail"')
    _, data = m.search(None, "FROM", addr, "SUBJECT", f'"{subject}"')
    ids = data[0].split()
    for i in ids:
        m.store(i, "+X-GM-LABELS", "\\Trash")
    m.logout()
    print(f"trashed {len(ids)}: {subject}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "send":
        send(sys.argv[2], sys.argv[3])
    elif cmd == "trash":
        trash(sys.argv[2])
    else:
        raise SystemExit(__doc__)
