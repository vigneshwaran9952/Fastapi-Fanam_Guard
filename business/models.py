from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime
from sqlalchemy.sql import func
from core.database import Base
from datetime import datetime

# ==========================================
# USER MODELS
# ==========================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    user_type = Column(String(50), nullable=False)  # e.g., 'business'
    user_country = Column(String(100), nullable=True)
    sub_category = Column(String(100), nullable=True)
    country_code = Column(String(10), nullable=True)
    phone_number = Column(String(20), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, index=True)
    resource_name = Column(String)
    sub_category_country = Column(String)
    resource_url = Column(String)
    created_on = Column(DateTime, default=datetime.utcnow)

class RegulatoryUser(Base):
    __tablename__ = "regulatory_users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    user_type = Column(String(50), nullable=False)  # e.g., 'regulator'
    user_country = Column(String(100), nullable=True)
    sub_category = Column(String(100), nullable=True)
    country_code = Column(String(10), nullable=True)
    phone_number = Column(String(20), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ==========================================
# PREFERENCES & SETTINGS
# ==========================================

class UserSettings(Base):
    __tablename__ = "business_user_settings"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), nullable=False)
    country = Column(String(100))
    sector = Column(String(100))
    language = Column(String(100))


class GuestUserUserSettings(Base):
    """
    Settings for unauthenticated/guest users.
    Imported from guest module for cross-compatibility.
    """
    __tablename__ = "guest_user_settings"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    country = Column(String(100), nullable=True)
    sector = Column(String(100), nullable=True)

# ==========================================
# CHAT & AI ACTIVITY
# ==========================================

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), index=True, nullable=False)
    session_id = Column(String(255), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=True, default="New Chat")
    chat_history = Column(Text, nullable=True, default="[]")  # Stored as JSON string
    stm_context = Column(Text, nullable=True, default="[]")   # Stored as JSON string
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Feedback(Base):
    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), index=True, nullable=False)
    session_id = Column(String(255), index=True, nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    feedback_type = Column(String(50), nullable=False)  # 'Up' or 'Down'
    feedback_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ==========================================
# COMPLIANCE TRACKING
# ==========================================

class ComplianceRuleStatus(Base):
    __tablename__ = "compliance_rule_status"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), index=True, nullable=False)
    name = Column(String(255), nullable=True)
    sub_category = Column(String(100), nullable=False)
    user_country = Column(String(100), nullable=False)
    rule_id = Column(String(100), index=True, nullable=False)
    rule_text = Column(Text, nullable=False)
    completed = Column(Boolean, default=False)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

   