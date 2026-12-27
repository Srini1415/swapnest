from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from ..policies import POLICIES, SUPPORT_EMAIL

router = APIRouter(tags=["policies"])


@router.get("/policies")
def get_policies():
    return POLICIES


@router.get("/public/account-deletion", response_class=HTMLResponse)
def public_account_deletion_page():
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>SwapNest — Account Deletion</title></head>
<body style="font-family: system-ui, sans-serif; max-width: 640px; margin: 40px auto; padding: 0 16px; line-height: 1.6;">
  <h1>SwapNest Account &amp; Data Deletion</h1>
  <p>You can request deletion of your SwapNest account and associated data in two ways:</p>
  <ol>
    <li><strong>In the app:</strong> Open <em>Profile &rarr; Request account deletion</em>.</li>
    <li><strong>By email:</strong> Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> from your account email with subject <em>Account Deletion Request</em>.</li>
  </ol>
  <p>When processed, your profile, listings, uploaded images, and messages are removed, except minimal redacted safety/abuse audit records retained where required by law.</p>
</body>
</html>"""
