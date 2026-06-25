"""
Business Utility Service - FastAPI Compatible Version

Includes:
- Password hashing
- Email sending (SMTP)
- Intent matching
- Content loader
"""

import bcrypt
import uuid
import os
import re
import smtplib
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from typing import Optional


# ============================================================
# CONFIGURATION (EDIT THESE)
# ============================================================

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_EMAIL = "your_email@gmail.com"        # <-- CHANGE THIS
SMTP_PASSWORD = "your_app_password_here"   # <-- CHANGE THIS


# ============================================================
# INTENTS
# ============================================================

INTENTS = {
    "BUSINESS_GLOBAL_EXPANSION": {
        "description": "User intends to expand business operations internationally",
        "utterances": [
            "I want to expand my business globally",
            "I plan to expand my business internationally",
            "I want my company to operate worldwide",
            "How can I expand my business globally?",
            "What should I consider before global expansion?",
            "I want to register my business in multiple countries",
            "I want to expand into multiple jurisdictions",
            "Cross-border operations",
            "International licensing requirements"
        ]
    }
}


# ============================================================
# PASSWORD FUNCTIONS
# ============================================================

def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password"""
    try:
        return bcrypt.checkpw(
            plain_password.encode(),
            hashed_password.encode()
        )
    except Exception:
        return False


# ============================================================
# EMAIL FUNCTIONS (SMTP)
# ============================================================

def send_email(subject: str, message: str, recipient: str) -> bool:
    """Generic email sender"""

    try:
        msg = MIMEText(message)
        msg["Subject"] = subject
        msg["From"] = SMTP_EMAIL
        msg["To"] = recipient

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_EMAIL, SMTP_PASSWORD)
        server.sendmail(SMTP_EMAIL, recipient, msg.as_string())
        server.quit()

        return True

    except Exception as e:
        print(f"Email sending failed: {e}")
        return False


def send_registration_email(name: str, email: str) -> bool:
    subject = "Fanam Guard Registration Confirmation"

    message = f"""
Dear {name},

Your account has been successfully created.

Username: {email}

Regards,
Fanam Guard Team
"""

    return send_email(subject, message, email)


def send_reset_token_email(name: str, email: str, token: str) -> bool:
    subject = "Fanam Guard - Password Reset"

    message = f"""
Dear {name},

You requested a password reset.

Reset Token: {token}

This token is valid for 1 hour.

Regards,
Fanam Guard Team
"""

    return send_email(subject, message, email)


# ============================================================
# INTENT MATCHING
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "combined_output_3.md")

MIN_KEYWORD_MATCH = 2


def normalize(text: str) -> set:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", "", text)
    return set(text.split())


def match_intent(user_question: str) -> Optional[str]:

    user_tokens = normalize(user_question)

    for intent_name, intent_data in INTENTS.items():
        for example in intent_data["utterances"]:
            example_tokens = normalize(example)

            common_words = user_tokens.intersection(example_tokens)

            if len(common_words) >= MIN_KEYWORD_MATCH:
                return intent_name

    return None


# ============================================================
# CONTENT LOADER
# ============================================================

def load_full_content() -> str:
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        print(f"File load error: {e}")
        return ""


# ============================================================
# BUSINESS CHAT INTENT HANDLER
# ============================================================

def chat_com(question: str) -> Optional[str]:
    """
    Simple intent-based content loader.
    """

    intent = match_intent(question)

    if intent:
        print(f"Matched Intent: {intent}")
        return load_full_content()

    return None