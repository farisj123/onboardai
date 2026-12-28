# OnboardAI — New Starter IT Setup Checklist & Chatbot

<p><img src="static/logo.svg" alt="OnboardAI logo" width="96" height="96"></p>

Copyright (c) 2026 Faris Ali Javed. All rights reserved.

OnboardAI helps companies get new starters ready on day 1: a secure IT setup
checklist (account, MFA, laptop, least-privilege software, security/GDPR
training, day-1 and week-1 check-ins), an explainable AI readiness score with
risks and recommendations, and a chatbot for common starter questions.

## Privacy & security
- Passwords PBKDF2-hashed; reset codes hashed and expire in 15 minutes.
- HttpOnly, SameSite session cookies (Secure on Render); security headers/CSP.
- Plans visible only to their creator or IT admin/agent; audit admin-only.
- Public stats are aggregate counts only — no names.
- Chatbot never asks for passwords/codes and warns users not to share them.
- No personal data or secrets in code; `ADMIN_EMAILS`, `BREVO_API_KEY` and
  `BREVO_SENDER_EMAIL` come from environment variables only.
- Email updates via Brevo to the registered creator only; demo accounts skipped.

## Run locally
`python3 app.py` then open http://localhost:8000
Demo user: demo@onboardai.app / DemoUser2026!
Demo IT admin: admin@onboardai.app / DemoAdmin2026!

## Tests
`python3 -m unittest discover -s tests -v`

## Honest limits
Simulated onboarding workflow — no live Active Directory/Microsoft 365 tenant.
Free Render SQLite can reset on redeploy/restart.
