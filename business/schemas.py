from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List

# ==========================================
# AUTHENTICATION & USER SCHEMAS
# ==========================================

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    user_type: str = Field(..., description="Must be 'business' or 'regulator'")
    country_code: Optional[str] = None
    phone_number: Optional[str] = None
    user_country: Optional[str] = None
    sub_category: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class LogoutRequest(BaseModel):
    email: EmailStr

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ChangePasswordRequest(BaseModel):
    email: EmailStr
    old_password: str
    new_password: str

class SaveSettingsRequest(BaseModel):
    email: EmailStr
    country: str
    sector: str
    language: str

# ==========================================
# CHAT & SESSION SCHEMAS
# ==========================================

class LoadSessionRequest(BaseModel):
    email: EmailStr
    session_id: str

class ChatRequest(BaseModel):
    email: EmailStr
    session_id: str
    question: str
    enhance_mode: bool = False
    deep_research_mode: bool = False

class RewriteRequest(BaseModel):
    email: EmailStr
    session_id: str
    question: str
    mode: Optional[str] = "rag"  # Added this so frontend can request deep/enhance rewrites

class ClickSuggestionRequest(BaseModel):
    email: EmailStr
    suggestion: str

class FeedbackSubmitRequest(BaseModel):
    email: EmailStr
    session_id: str
    question: str
    answer: str
    feedback_type: str = Field(..., description="E.g., 'Up' or 'Down'")
    feedback_text: Optional[str] = ""

class TextToSpeechRequest(BaseModel):
    email: EmailStr
    text: str

# ==========================================
# COMPLIANCE & REGULATOR SCHEMAS
# ==========================================

class ComplianceStoreRequest(BaseModel):
    email: EmailStr
    sub_category: str
    user_country: str
    compliance_completed: List[str] = Field(default_factory=list, description="List of completed rule IDs")

class DisplayRulesRequest(BaseModel):
    email: EmailStr
    sub_category: str
    user_country: str

class ComplianceCompareRequest(BaseModel):
    category: str
    country1: str
    country2: str
    country3: Optional[str] = None

class RegulatorChatRequest(BaseModel):
    email: EmailStr
    session_id: str
    question: str
    enhance_mode: bool = False
    deep_research_mode: bool = False
    query_mode: bool = False  # Used to route to the SQL compliance bot

class ComplianceBotRequest(BaseModel):
    question: str

 