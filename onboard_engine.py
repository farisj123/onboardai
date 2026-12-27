"""OnboardAI planning and chatbot rules.

Copyright (c) 2026 Faris Ali Javed. All rights reserved.
Explainable, privacy-first rules: no personal data leaves this module and the
chatbot never asks for passwords, codes or identity documents.
"""
from datetime import date

DEPARTMENT_SOFTWARE = {
    "IT": ["Microsoft 365", "ServiceNow / Jira", "Remote support tool", "Password manager"],
    "Finance": ["Microsoft 365", "Finance system (least-privilege role)", "Password manager"],
    "HR": ["Microsoft 365", "HR system (least-privilege role)", "Password manager"],
    "NHS / Healthcare": ["Microsoft 365", "Clinical / EPR system training", "Smartcard guidance"],
    "Customer Service": ["Microsoft 365", "CRM / telephony", "Knowledge base"],
    "Operations": ["Microsoft 365", "Operations dashboard", "Password manager"],
    "Other": ["Microsoft 365", "Password manager"],
}
PRIVILEGED_WORDS = ("admin", "administrator", "engineer", "finance", "payroll", "security", "manager")


def build_plan(department, role, start_date, work_mode, laptop_ready, manager_named):
    """Return checklist tasks, readiness score, risks and recommendations."""
    dept = department if department in DEPARTMENT_SOFTWARE else "Other"
    role_l = (role or "").lower()
    privileged = any(word in role_l for word in PRIVILEGED_WORDS)
    try:
        days = (date.fromisoformat(start_date) - date.today()).days
    except Exception:
        days = 14

    tasks = [
        ("Create user account with least-privilege groups", "IT", "Before day 1"),
        ("Enrol multi-factor authentication (MFA)", "New starter + IT", "Day 1"),
        ("Issue laptop, charger and headset; record asset tag only", "IT", "Before day 1"),
        ("Confirm manager and buddy / welcome contact", "Manager", "Before day 1"),
        ("Complete security awareness and phishing training", "New starter", "Week 1"),
        ("Complete data protection / GDPR essentials", "New starter", "Week 1"),
        ("Set up email signature and calendar working hours", "New starter", "Day 1"),
        ("Day-1 check-in: can the starter sign in and work?", "IT + Manager", "Day 1"),
        ("Week-1 check-in: access, software and training review", "Manager", "Week 1"),
    ]
    for software in DEPARTMENT_SOFTWARE[dept]:
        tasks.append((f"Install / grant access: {software}", "IT", "Before day 1"))
    if work_mode in ("Remote", "Hybrid"):
        tasks.append(("Test VPN / secure remote access and home-working guidance", "IT", "Day 1"))
    if privileged:
        tasks.append(("IT Security approval for privileged access; no standing admin by default", "IT Security", "Before day 1"))
    if dept == "NHS / Healthcare":
        tasks.append(("Confirm information-governance and smartcard process with local policy", "Manager + IT", "Week 1"))

    risks, recommendations = [], []
    score = 100
    if days < 0:
        risks.append("Start date is in the past — check the date.")
        score -= 25
    elif days <= 2:
        risks.append("Start date is very soon — account and laptop must be prioritised.")
        score -= 20
    elif days <= 5:
        risks.append("Start date is within a week — order equipment now.")
        score -= 10
    if not laptop_ready:
        risks.append("Laptop not confirmed ready.")
        score -= 20
        recommendations.append("Reserve and build the laptop before the start date.")
    if not manager_named:
        risks.append("Manager / buddy not confirmed.")
        score -= 15
        recommendations.append("Name a manager and buddy so the starter knows who to ask.")
    if privileged:
        risks.append("Role may need privileged access — approve separately, least privilege first.")
        score -= 10
        recommendations.append("Grant standard access first; add privileged groups only after approval.")
    if work_mode == "Remote":
        recommendations.append("Ship equipment early and book a video day-1 setup call.")
    if not recommendations:
        recommendations.append("Plan looks ready — complete the checklist and do the day-1 check-in.")

    return {
        "tasks": [{"title": t, "owner": o, "due": d, "done": False} for t, o, d in tasks],
        "readiness": max(0, min(100, score)),
        "risks": risks,
        "recommendations": recommendations,
        "privileged": privileged,
        "days_to_start": days,
    }


CHAT_RULES = [
    (("password", "sign in", "login", "locked"),
     "Never share your password or MFA code with anyone, including IT. If you are locked out, use your organisation's official password-reset route or contact the service desk through its published number."),
    (("mfa", "authenticator", "two factor", "2fa"),
     "Set up MFA on day 1 with IT guidance: install the approved authenticator app, scan the QR code shown only to you, and store recovery options securely. Never approve an MFA prompt you did not start."),
    (("laptop", "computer", "equipment", "headset"),
     "Your laptop should be ready before day 1 with charger and headset. Check the asset tag is recorded, sign in once with IT nearby, and report faults early so a swap can be arranged."),
    (("first day", "day 1", "start"),
     "On day 1: meet your manager/buddy, sign in, enrol MFA, check email and calendar, confirm your software works, and agree your week-1 training. Ask early — no question is too small."),
    (("software", "access", "permission", "groups"),
     "Access follows least privilege: you get the software and groups your role needs, approved by your manager. Privileged access needs extra IT Security approval and is never shared."),
    (("phishing", "security", "suspicious", "email"),
     "Treat unexpected emails carefully: check the sender, do not enter your password from an email link, and report suspicious messages with your organisation's report-phish button or to IT."),
    (("gdpr", "privacy", "data"),
     "Only access personal data your role needs, keep screens locked, and complete data-protection training in week 1. If unsure, ask your manager or data-protection lead before sharing anything."),
    (("remote", "vpn", "home"),
     "For remote work: use the approved VPN/secure access, keep your device updated and locked, work in a private space for sensitive calls, and never use public Wi-Fi without the approved protection."),
    (("training", "course", "learn"),
     "Week-1 training usually covers security awareness, phishing, data protection and your core systems. Your manager confirms deadlines; complete them in work time and keep certificates."),
]


def chat_answer(message):
    text = (message or "").lower().strip()
    if any(word in text for word in ("my password is", "code is", "otp", "pin is")):
        return ("Please do not share passwords, PINs or codes here or with anyone. "
                "If you already shared one, change your password through the official route and tell IT immediately.")
    for keywords, answer in CHAT_RULES:
        if any(keyword in text for keyword in keywords):
            return answer
    return ("I can help with day-1 setup, MFA, laptop, software access, security, privacy, "
            "remote working and training. Try asking: “How do I set up MFA?” "
            "Please do not share passwords, codes or personal documents.")
