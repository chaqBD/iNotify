import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

SMTP_HOST = os.environ.get("SMTP_HOST")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER")
SMTP_PASS = os.environ.get("SMTP_PASS")
SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USER or "inotify@example.com")


def smtp_configured() -> bool:
    return bool(SMTP_HOST and SMTP_USER and SMTP_PASS)


def render_digest_html(domain: str, items: list[dict]) -> str:
    rows = []
    for it in items:
        score = it.get("llm_score")
        score_label = f"{score:.0f}/100" if score is not None else f"match {it.get('keyword_score', 0):.2f}"
        reason = it.get("reason") or ""
        rows.append(f"""
        <tr>
          <td style="padding:12px 0;border-bottom:1px solid #eee;">
            <a href="{escape(it.get('url') or '#')}" style="font-size:16px;font-weight:600;color:#1a1a1a;text-decoration:none;">
              {escape(it['title'])}
            </a>
            <div style="color:#666;font-size:13px;margin-top:4px;">
              {escape(it.get('venue') or it.get('source', '').upper())} &middot; {escape(it.get('published_date') or '')}
              &middot; <span style="color:#2563eb;">{escape(score_label)}</span>
            </div>
            {f'<div style="color:#444;font-size:14px;margin-top:6px;">{escape(reason)}</div>' if reason else ''}
          </td>
        </tr>""")
    body = "".join(rows) or "<tr><td>No new items this run.</td></tr>"
    return f"""
    <html><body style="font-family:-apple-system,Segoe UI,Arial,sans-serif;max-width:640px;margin:0 auto;">
      <h2 style="color:#1a1a1a;">Research alert digest</h2>
      <p style="color:#666;">New items matching: <em>{escape(domain)}</em></p>
      <table style="width:100%;border-collapse:collapse;">{body}</table>
      <p style="color:#999;font-size:12px;margin-top:24px;">You are receiving this because you subscribed on iNotify.</p>
    </body></html>
    """


def send_digest(to_email: str, domain: str, items: list[dict]) -> bool:
    if not smtp_configured():
        return False
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"{len(items)} new research item(s): {domain[:60]}"
    msg["From"] = SMTP_FROM
    msg["To"] = to_email
    msg.attach(MIMEText(render_digest_html(domain, items), "html"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.sendmail(SMTP_FROM, [to_email], msg.as_string())
    return True
