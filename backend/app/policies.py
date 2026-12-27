import os

TERMS_VERSION = "2026-12-v2"
PRIVACY_VERSION = "2026-12-v2"
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "support@swapnest.example")

POLICIES = {
    "terms_version": TERMS_VERSION,
    "privacy_version": PRIVACY_VERSION,
    "support_email": SUPPORT_EMAIL,
    "pilot_area": "Charlotte, NC",
    "principles": [
        "SwapNest is an 18+ community for home exchanges (using SwapNest credits) and free neighborhood sharing (zero payments or credits).",
        "Reciprocity in free community sharing is voluntary. Completing a community exchange adds a record to your profile, never a debt.",
        "Verification signals show specific verified facts (such as verified email or completed exchanges). They do not guarantee personal safety.",
        "Use private in-app messaging to coordinate. Never post exact home addresses or private phone numbers publicly.",
    ],
    "prohibited": [
        "Payments, cash requests, tips, or commercial listings in free community posts",
        "Vehicle lending or swaps, rides, or transport of strangers",
        "Childcare, unsupervised services involving minors, medical care, or licensed high-risk work",
        "Child Sexual Abuse and Exploitation (CSAE) or any content/behavior endangering minors (strict zero-tolerance; reported to NCMEC/authorities)",
        "Weapons, controlled substances, hazardous materials, or dangerous power/industrial equipment",
        "Harassment, scraping, fake profiles, or sharing others' private information",
    ],
    "child_safety_policy": {
        "minimum_age": 18,
        "csae_zero_tolerance": True,
        "reporting_channel": "Use the in-app Report button on any listing, message, or user profile, or email the designated Safety Officer at " + SUPPORT_EMAIL,
        "enforcement": "Accounts violating child safety or CSAE rules are immediately suspended and reported to applicable law enforcement and NCMEC.",
    },
    "emergency_notice": "SwapNest is not an emergency service. If you are in immediate danger, call 911 or local emergency services.",
    "account_deletion": {
        "in_app": "Profile -> Settings -> Request account deletion",
        "web_endpoint": "/public/account-deletion",
        "summary": "Submitting a deletion request immediately revokes sessions, anonymizes profile PII, cancels active listings and pending swaps, and deletes uploaded images; minimal safety/audit logs are retained only where legally required.",
    },
}
