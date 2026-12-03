"""Synthetic knowledge base for the fictional company "Moonlit Commerce Inc.".

Fully deterministic. Problems are introduced on purpose (stale/conflicting versions,
duplicates, missing metadata, broken links, orphan chunks, missing embeddings).
Benchmark expected IDs are defined here by hand, independent of any analysis code.
"""
from __future__ import annotations

REF_DATE = "2026-12-03"  # fixed "today" so results are reproducible

# (id, title, category, last_modified, owner, department, content, links, source_status)
_D = []


def d(id, title, cat, date, owner, dept, content, links=None, status=200):
    _D.append(
        dict(id=id, title=title, category=cat, last_modified=date, owner=owner,
             department=dept, content=content, links=links or [], source_status=status)
    )


REFUND_V2 = (
    "Refund Policy (2026)\n\n"
    "Customers may request a refund within 48 hours of purchase. Refund requests are reviewed by the billing team.\n\n"
    "Refunds are issued to the original payment method within 5 business days after approval.\n\n"
    "Digital subscriptions can be cancelled at any time, and unused whole months are refunded."
)

# --- Refunds
d("refund-policy-v2", "Refund Policy (2026)", "refund", "2026-09-15", "Finance Ops", "Finance", REFUND_V2)
d("refund-policy-v1", "Refund Policy (2023)", "refund", "2023-02-10", "Finance Ops", "Finance",
  "Refund Policy (2023)\n\n"
  "Customers may request a refund within 24 hours of purchase. Refund requests are reviewed by the support team.\n\n"
  "Refunds are issued to the original payment method within 10 business days after approval.")
d("refund-policy-copy", "Refund Policy (2026) copy", "refund", "2026-09-15", "", "Finance", REFUND_V2)
d("refund-policy-summary", "Refund Summary", "refund", "2026-09-01", "", "Finance",
  "Refund Summary\n\n"
  "Customers may request a refund within 48 hours of purchase. The billing team reviews each refund request.\n\n"
  "Refunds are issued to the original payment method within 5 business days after approval.")
d("refund-faq", "Refund FAQ", "refund", "2026-10-01", "Support Enablement", "Support",
  "Refund FAQ\n\n"
  "Q: How long do I have to request a refund? A: You have 48 hours from the time of purchase.\n\n"
  "Q: How fast will I get my money back? A: Within 5 business days after your refund is approved.")
d("refund-exceptions-enterprise", "Enterprise Refund Exceptions", "refund", "2026-08-12", "Finance Ops", "Finance",
  "Enterprise Refund Exceptions\n\n"
  "Enterprise contracts follow the terms in the signed agreement. Standard refund windows do not apply to enterprise contracts.")

# --- Support
d("support-sla", "Support SLA", "support", "2026-07-02", "Support Lead", "Support",
  "Support SLA\n\n"
  "Premium customers receive a first response within 4 hours. Standard customers receive a first response within 24 hours.\n\n"
  "Support is available Monday to Friday, 9am to 6pm Moonlit time.")
d("support-sla-legacy", "Support SLA (legacy)", "support", "2022-05-20", "Support Lead", "Support",
  "Support SLA (legacy)\n\n"
  "Premium customers receive a first response within 12 hours. Standard customers receive a first response within 48 hours.")
d("support-escalation", "Escalation Procedure", "support", "2026-06-11", "Support Lead", "Support",
  "Escalation Procedure\n\n"
  "Tickets unresolved after 3 days are escalated to a team lead. Critical outages are escalated immediately to the on-call engineer.")
d("support-tone-guide", "Customer Communication Guide", "support", "2026-03-04", "Support Enablement", "Support",
  "Customer Communication Guide\n\n"
  "Always greet customers by name and confirm the problem before proposing a fix. Avoid internal jargon.")

# --- Employee handbook
d("handbook-pto", "Paid Time Off", "handbook", "2026-01-10", "People Ops", "HR",
  "Paid Time Off\n\n"
  "Full-time employees receive 25 days of paid time off per year. Unused days up to 5 may be carried over to the next year.")
d("handbook-pto-2022", "Paid Time Off (2022)", "handbook", "2022-03-01", "People Ops", "HR",
  "Paid Time Off (2022)\n\n"
  "Full-time employees receive 15 days of paid time off per year. Unused days may not be carried over.")
d("handbook-remote", "Remote Work", "handbook", "2026-02-14", "People Ops", "HR",
  "Remote Work\n\n"
  "Employees may work remotely up to 3 days per week with manager approval. Core hours are 10am to 3pm.")
d("handbook-conduct", "Code of Conduct", "handbook", "2024-06-01", "People Ops", "HR",
  "Code of Conduct\n\n"
  "Employees must treat colleagues with respect. Harassment of any kind is not tolerated.")
d("handbook-onboarding", "New Hire Onboarding", "handbook", "2026-04-09", "", "",
  "New Hire Onboarding\n\n"
  "New hires receive a laptop and account access on their first day. A buddy is assigned for the first month.")
d("handbook-benefits", "Benefits Overview", "handbook", "2026-05-20", "People Ops", "HR",
  "Benefits Overview\n\n"
  "Health insurance coverage begins on the first day of employment. The company matches retirement contributions up to 4 percent.")

# --- Travel
d("travel-policy", "Travel Policy", "travel", "2026-03-18", "Finance Ops", "Finance",
  "Travel Policy\n\n"
  "Employees book economy class for flights shorter than 6 hours. Hotel stays are reimbursed up to 180 dollars per night.\n\n"
  "Travel must be approved at least 7 days in advance.")
d("travel-policy-2023", "Travel Policy (2023)", "travel", "2023-07-05", "Finance Ops", "Finance",
  "Travel Policy (2023)\n\n"
  "Employees book economy class for flights shorter than 4 hours. Hotel stays are reimbursed up to 120 dollars per night.\n\n"
  "Travel must be approved at least 14 days in advance.")
d("travel-expenses", "Expense Reports", "travel", "2026-03-18", "Finance Ops", "Finance",
  "Expense Reports\n\n"
  "Expense reports must be submitted within 30 days of the trip. Receipts are required for every expense over 25 dollars.")
d("travel-rental-cars", "Rental Cars", "travel", "2026-03-20", "Finance Ops", "Finance",
  "Rental Cars\n\n"
  "Rental cars are permitted when public transport is unavailable. Book through the approved vendor portal.",
  links=["https://intranet.moonlit.example/vendors/cars"])

# --- Security
d("sec-password", "Password Policy", "security", "2026-05-02", "Security Team", "Security",
  "Password Policy\n\n"
  "Passwords must be at least 14 characters long. Passwords expire every 180 days.")
d("sec-password-2022", "Password Policy (2022)", "security", "2022-09-14", "Security Team", "Security",
  "Password Policy (2022)\n\n"
  "Passwords must be at least 8 characters long. Passwords expire every 90 days.")
d("sec-mfa", "Multi-Factor Authentication", "security", "2026-05-02", "Security Team", "Security",
  "Multi-Factor Authentication\n\n"
  "Multi-factor authentication is required for all employee accounts. Hardware security keys are required for administrators.")
d("sec-incident", "Incident Reporting", "security", "2026-08-21", "Security Team", "Security",
  "Incident Reporting\n\n"
  "Security incidents must be reported within 1 hour of discovery. Report incidents to the security operations channel.")
d("sec-data-classification", "Data Classification", "security", "2026-02-02", "Security Team", "",
  "Data Classification\n\n"
  "Data is classified as public, internal, confidential, or restricted. Restricted data must be encrypted at rest.")
d("sec-awareness", "Security Awareness Training", "security", "2024-02-15", "Security Team", "Security",
  "Security Awareness Training\n\n"
  "All employees complete security awareness training once per year.")

# --- Product docs
d("prod-install", "Moonlight Gateway Installation", "product", "2026-09-08", "Platform Team", "Engineering",
  "Moonlight Gateway Installation\n\n"
  "Install the gateway with the provided package manager command. The gateway requires 4 GB of memory.")
d("prod-api-limits", "Moonlight API Rate Limits", "product", "2026-09-08", "Platform Team", "Engineering",
  "Moonlight API Rate Limits\n\n"
  "The API allows 100 requests per minute per key. Exceeding the limit returns HTTP status 429.")
d("prod-api-limits-v1", "API Rate Limits (v1)", "product", "2024-01-12", "Platform Team", "Engineering",
  "API Rate Limits (v1)\n\n"
  "The API allows 60 requests per minute per key. Exceeding the limit returns HTTP status 429.")
d("prod-release-notes", "Release Notes 4.2", "product", "2026-10-20", "Platform Team", "Engineering",
  "Release Notes 4.2\n\n"
  "Version 4.2 adds single sign-on and improves dashboard load time.")
d("prod-legacy-sdk", "Legacy SDK Guide", "product", "2021-04-01", "Platform Team", "Engineering",
  "", status=404)
d("prod-troubleshooting", "Troubleshooting", "product", "2026-07-15", "Platform Team", "Engineering",
  "Troubleshooting\n\n"
  "If the gateway fails to start, check the log file and confirm the port is free. See the diagnostics guide for details.",
  links=["https://intranet.moonlit.example/diag", "https://intranet.moonlit.example/logs"])

# --- FAQ
d("faq-general", "General FAQ", "faq", "2026-06-01", "Support Enablement", "Support",
  "General FAQ\n\n"
  "Q: Where is Moonlit Commerce headquartered? A: Our headquarters is in Lunaville.\n\n"
  "Q: How do I contact support? A: Email the help desk or open a ticket.")
d("faq-billing", "Billing FAQ", "faq", "2026-06-01", "Support Enablement", "",
  "Billing FAQ\n\n"
  "Q: When am I billed? A: Subscriptions are billed on the first day of each month. Invoices are available in the account portal.")
d("faq-returns-physical", "Physical Product Returns", "faq", "2026-06-01", "Support Enablement", "Support",
  "Physical Product Returns\n\n"
  "Physical products may be returned within 30 days of delivery in original packaging.")

DOCUMENTS = _D

# Links that the (simulated, offline) link checker treats as broken.
DEAD_LINKS = {
    "https://intranet.moonlit.example/vendors/cars",
    "https://intranet.moonlit.example/diag",
    "https://intranet.moonlit.example/logs",
}

# (doc_id, chunk seq) whose embeddings were never created.
MISSING_EMBEDDINGS = [
    ("refund-policy-v2", 0),
    ("support-sla", 0),
    ("sec-password", 0),
    ("travel-policy", 0),
    ("handbook-remote", 0),
]

# Chunks whose source document no longer exists.
ORPHAN_CHUNKS = [
    ("orphan-1", "deleted-refund-draft",
     "Customers may request a refund within 72 hours of purchase. This draft was never approved."),
    ("orphan-2", "deleted-sla-draft",
     "Premium customers receive a first response within 2 hours of purchase of a support plan."),
    ("orphan-3", "deleted-password-draft",
     "Passwords must be at least 10 characters long and expire every 365 days."),
]

# Independently defined benchmark: question -> relevant document IDs.
QUESTIONS = [
    ("q01", "How long do customers have to request a refund?", ["refund-policy-v2", "refund-faq"]),
    ("q02", "How many business days until a refund is issued?", ["refund-policy-v2", "refund-faq"]),
    ("q03", "Do standard refund windows apply to enterprise contracts?", ["refund-exceptions-enterprise"]),
    ("q04", "What is the first response time for premium support customers?", ["support-sla"]),
    ("q05", "When are unresolved support tickets escalated to a team lead?", ["support-escalation"]),
    ("q06", "How many paid time off days do full-time employees receive?", ["handbook-pto"]),
    ("q07", "How many days per week may employees work remotely?", ["handbook-remote"]),
    ("q08", "When does health insurance coverage begin?", ["handbook-benefits"]),
    ("q09", "Which flights require economy class?", ["travel-policy"]),
    ("q10", "What is the hotel reimbursement limit per night?", ["travel-policy"]),
    ("q11", "When must expense reports be submitted?", ["travel-expenses"]),
    ("q12", "How long must a password be?", ["sec-password"]),
    ("q13", "How often do passwords expire?", ["sec-password"]),
    ("q14", "Who must use multi-factor authentication?", ["sec-mfa"]),
    ("q15", "How quickly must security incidents be reported?", ["sec-incident"]),
    ("q16", "What are the data classification levels?", ["sec-data-classification"]),
    ("q17", "How many API requests per minute are allowed?", ["prod-api-limits"]),
    ("q18", "How much memory does the gateway require?", ["prod-install"]),
    ("q19", "What does version 4.2 add?", ["prod-release-notes"]),
    ("q20", "How long do I have to return a physical product?", ["faq-returns-physical"]),
    ("q21", "When are subscriptions billed?", ["faq-billing"]),
]

CATEGORY_DEPARTMENT = {
    "refund": "Finance", "support": "Support", "handbook": "HR", "travel": "Finance",
    "security": "Security", "product": "Engineering", "faq": "Support",
}
