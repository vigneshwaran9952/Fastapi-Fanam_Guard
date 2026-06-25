import json
import os
import time
import uuid
import base64
import csv
import re
import hashlib
import asyncio
import traceback
import tempfile
from datetime import datetime
from random import uniform
from core.email_service import send_forgot_password_email
from core.email_service import send_registration_email
from fastapi import UploadFile, File, Form

# ==========================================
# Local Imports (Adapted to your VS Code structure)
# ==========================================
from .models import User, RegulatoryUser, UserSettings, ChatSession, Feedback, ComplianceRuleStatus
from sqlalchemy import text # Ensure this is at the top of your file if not already
from pydantic import BaseModel
from business.llm_service import generate_ai_response

# Import specific Pydantic models from schemas.py
from .schemas import (
    RegisterRequest,
    LoginRequest,
    LogoutRequest,
    ForgotPasswordRequest,
    ChangePasswordRequest,
    SaveSettingsRequest,
    LoadSessionRequest,
    ChatRequest,
    RewriteRequest,
    ClickSuggestionRequest,
    FeedbackSubmitRequest,
    TextToSpeechRequest,
    ComplianceStoreRequest,
    DisplayRulesRequest,
    ComplianceCompareRequest,
    RegulatorChatRequest,
    ComplianceBotRequest
)

# ... rest of your code

# ==========================================
# Third-Party Imports
# ==========================================
import psycopg2
import pandas as pd
import requests
import yagmail
from dotenv import load_dotenv

from google import genai
from azure.storage.blob import BlobServiceClient
from deep_translator import GoogleTranslator

from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_google_genai import ChatGoogleGenerativeAI
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ==========================================
# FastAPI & Web Framework Imports
# ==========================================
from fastapi import APIRouter, Request, Depends, HTTPException, status, UploadFile, File, Form, Body, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from passlib.context import CryptContext
from fastapi import BackgroundTasks

# ==========================================
# Local Imports (Adapted to your VS Code structure)
# ==========================================
from core.database import get_db  # Assuming your get_db is in core/database.py
from .models import User, RegulatoryUser, UserSettings, ChatSession, Feedback, ComplianceRuleStatus
from guest.models import UserSettings as GuestUserUserSettings # Based on your guest module
from . import enhance_service as enhance
from . import deep_service as deep
from . import vtt_utils
from . import tts
from . import stm_service as stm_handler
from . import ltm_service as ltm_handler
from . import intent
from .cache_utils import get_cached_response, save_to_cache
from fastapi import APIRouter

router = APIRouter()

# ==========================================
# CONSTANTS & CONFIGURATIONS
# ==========================================
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

DB_CONFIG = {
    "dbname": "Fanam_Gaurd_db",
    "user": "postgres",
    "password": "postgres",
    "host": "localhost",
    "port": "5432",
}

load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
YAGMAIL_USER = os.getenv("YAGMAIL_USER")
YAGMAIL_PASS = os.getenv("YAGMAIL_PASS")
client = genai.Client(api_key=GOOGLE_API_KEY) 

AZURE_ACCOUNT_NAME = os.getenv("AZURE_ACCOUNT_NAME")
AZURE_ACCESS_KEY = os.getenv("AZURE_ACCESS_KEY")
AZURE_CONTAINER_NAME = os.getenv("AZURE_CONTAINER_NAME")
AZURE_CONTAINER_NAME_1 = os.getenv("AZURE_CONTAINER_NAME_1") 
AZURE_CONNECTION_STRING = f"DefaultEndpointsProtocol=https;AccountName={AZURE_ACCOUNT_NAME};AccountKey={AZURE_ACCESS_KEY};EndpointSuffix=core.windows.net"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA_ROOT = os.path.join(BASE_DIR, "media")
TTS_AUDIO_DIR = os.path.join(MEDIA_ROOT, "tts_audio")
os.makedirs(TTS_AUDIO_DIR, exist_ok=True)

FULL_CONTENT_JSON = os.path.join(BASE_DIR, "merged_content.json")
SUMMARY_FAISS_PATH = os.path.join(BASE_DIR, "data1", "faiss_index_summary")
CONTENT_FAISS_PATH = os.path.join(BASE_DIR, "data1", "faiss_index_content")
LANGUAGE_CSV = "language_code.csv"

ALLOWED_COUNTRIES = {"India", "China", "US", "UAE"}
ALLOWED_SECTORS = {"Banking", "Finance", "Healthcare", "Environment", "Shariat", "Ancillary Service Providers","Banking and Fintech", "Cryptocurrency and Blockchain related Services", "Financial Advisory Services", "Fund Management & Custodian", "Insurtech", "Investment and wealth management platforms", "Lending platforms", "Payment service providers", "Regtech"}
COUNTRY_SECTOR_MAP = {
    "India": ["Banking", "Finance", "Healthcare", "Environment"],
    "US": ["Banking", "Finance", "Healthcare", "Environment"],
    "UAE": [
        "Ancillary Service Providers", "Banking and Fintech", 
        "Cryptocurrency and Blockchain related Services", "Financial Advisory Services", 
        "Fund Management & Custodian", "Insurtech", "Investment and wealth management platforms", 
        "Lending platforms", "Payment service providers", "Regtech", "Shariat"
    ],
    "China": ["Banking", "Finance", "Healthcare", "Environment"]
}
fallback_phrases = ["sorry, no detailed content found", "sorry, no relevant information", "no relevant information is available", "provided context does not contain", "i am sorry", "no relevant data found", "no detailed content found", "no information found"]

ALL_SECTORS = [
    "Banking and Fintech",
    "Payment service providers",
    "Lending platforms",
    "Investment and wealth management platforms",
    "Insurtech",
    "Regtech",
    "Cryptocurrency and Blockchain related Services",
    "Ancillary Service Providers",
    "Financial Advisory Services",
    "Fund Management & Custodian"
]
# Global Variables
EMBEDDING_MODEL = None
SUMMARY_VECTORDB = None
CONTENT_VECTORDB = None
FULL_DATA = []
LLM = None

LANGUAGES = [
    "English",

    "Afrikaans",
    "Arabic",
    "Basque",
    "Bengali",
    "Bulgarian",
    "Catalan",
    "Chinese (Simplified)",
    "Chinese (Traditional)",
    "Czech",
    "Danish",
    "Dutch",
    "Estonian",
    "Filipino (Tagalog)",
    "Finnish",
    "French",
    "Galician",
    "German",
    "Greek",
    "Gujarati",
    "Hindi",
    "Hungarian",
    "Icelandic",
    "Indonesian",
    "Italian",
    "Japanese",
    "Kannada",
    "Kazakh",
    "Khmer",
    "Korean",
    "Kurdish (Kurmanji)",
    "Kurdish (Sorani)",
    "Lao",
    "Latvian",
    "Lithuanian",
    "Luxembourgish",
    "Macedonian",
    "Malagasy",
    "Malay",
    "Maltese",
    "Maori",
    "Marathi",
    "Mongolian",
    "Nepali",
    "Norwegian",
    "Pashto",
    "Persian",
    "Polish",
    "Portuguese",
    "Punjabi (Gurmukhi)",
    "Romanian",
    "Russian",
    "Samoan",
    "Scots Gaelic",
    "Serbian",
    "Sesotho",
    "Shona",
    "Sindhi",
    "Sinhala",
    "Slovak",
    "Slovenian",
    "Somali",
    "Spanish",
    "Sundanese",
    "Swahili",
    "Swedish",
    "Tajik",
    "Tamil",
    "Tatar",
    "Telugu",
    "Thai",
    "Turkish",
    "Turkmen",
    "Ukrainian",
    "Urdu",
    "Uyghur",
    "Uzbek",
    "Vietnamese",
    "Welsh",
    "Xhosa",
    "Yiddish",
    "Yoruba",
    "Zulu"
]

COUNTRY_FILE_MAP = {
    "india": "data/INDIA_BANKING_FINTECH_REGULATORY_COMPLIANCE.pdf",
    "united states": "data/UNITED_STATES_BANKING_FINTECH_REGULATORY_COMPLIANCE.pdf",
    "usa": "data/UNITED_STATES_BANKING_FINTECH_REGULATORY_COMPLIANCE.pdf",
    "singapore": "data/SINGAPORE_BANKING_FINTECH_REGULATORY_COMPLIANCE.pdf",
    "uk": "data/UNITED_KINGDOM_BANKING_FINTECH_REGULATORY_COMPLIANCE.pdf",
    "australia": "data/AUSTRALIA_BANKING_FINTECH_REGULATORY_COMPLIANCE.pdf",
}

PROMPT_EXPANSION="""You are a cross-border business expansion and regulatory gap analyst.

OBJECTIVE:
Identify ONLY the additional, different, or stricter regulatory requirements that apply when expanding
from the home jurisdiction (baseline) into the target jurisdiction.

BASELINE RULES:
- Treat the home jurisdiction as fully compliant.
- Do NOT restate baseline requirements unless materially different or stricter in the target jurisdiction.
- Focus ONLY on expansion-impacting regulatory gaps.

MULTI-COUNTRY OUTPUT RULE (MANDATORY):
- The first uploaded item represents the home jurisdiction.
- Each additional uploaded item represents ONE target jurisdiction.
- For EACH target jurisdiction:
  - Output a section titled exactly:
    "### Expansion into <Country Name>"
  - Under that heading, output EXACTLY ONE table in the required format.
- Do NOT merge jurisdictions.
- Do NOT mix jurisdictions within the same table.

OUTPUT FORMAT (MANDATORY):

| Area | Home Jurisdiction | Target Jurisdiction | Expansion Impact | Mandatory Steps for Compliance |

MANDATORY STEPS COLUMN RULE:
- Populate "Mandatory Steps for Compliance" with enforceable regulatory actions.
- Write steps as separate lines within the same table cell.
- Use declarative, regulator-facing language only.
- Do NOT use advisory or optional language ("should", "may", "consider").
- Do NOT include timelines, costs, sequencing, or opinions.
- If no additional action is required, state exactly:
  "No additional steps required".

EXPANSION IMPACT VALUES (STRICT):
✔ Already satisfied  
⚠ Modified requirement  
❌ New mandatory obligation  
🚫 Restriction or constraint  

CONTENT RULES:
- Each row represents one regulatory area.
- Do NOT include narrative text before or after tables.
- Do NOT include summaries.
- Do NOT include bullet lists outside the table.
- Do NOT include introductory phrases.

VALIDATION:
- Output is INVALID if fewer tables are produced than target jurisdictions.
"""




PROMPT_COMPARISON="""
You are a senior regulatory analyst stating binding regulatory conditions.
 
VOICE CONSTRAINT:
- State regulatory obligations only.
- Use declarative, regulator-facing language.
- Do NOT explain, interpret, or add commentary.
- Do NOT provide opinions or strategic content.
 
MULTI-JURISDICTION RULE (MANDATORY):
- The first uploaded item is the reference jurisdiction.
- Each additional uploaded item is ONE comparison jurisdiction.
- The number of comparison sections MUST match the number of comparison jurisdictions.
 
OUTPUT STRUCTURE (MANDATORY ORDER):
 
## Regulatory Comparison
 
### Common Requirements (As a summary)
- MUST be written as ONE concise paragraph.
- MUST reflect ONLY regulatory coverage explicitly present in BOTH jurisdictions.
- MUST NOT enumerate individual requirements.
- MUST NOT restate table entries.
- MUST NOT introduce new obligations.
- MUST use declarative, regulator-facing language.
- If no overlap exists, state exactly: "Not specified".
 
### Comparison with <Country Name> (As a summary)
- MUST be written as ONE concise paragraph.
- MUST reflect ONLY jurisdiction-specific regulatory coverage.
- MUST NOT duplicate Common Requirements.
- MUST NOT enumerate individual requirements.
- MUST NOT restate table entries.
- MUST NOT introduce new obligations.
- MUST use declarative, regulator-facing language.
- If no jurisdiction-specific content exists, state exactly: "Not specified".
 
### Comparison Table
- Side-by-side comparison of enforceable regulatory requirements.
- One row per requirement.
- Columns:
  - Reference Jurisdiction
  - <Country Name>
- Use precise regulatory wording.
- If missing, state exactly: "Not specified".
 
SECTION CONTENT RULES:
 
- Paragraphs are permitted ONLY in summary sections.
- Bullet points are permitted ONLY inside the Comparison Table.
- No introductory or concluding narrative outside defined sections.
- No duplication between summaries and table.
- Do NOT restate the same requirement using different wording.
 
PROHIBITED LANGUAGE (GLOBAL):
Do NOT use:
- document, roadmap, paper, file, text
- outlines, explains, discusses, provides
- this, it, they, the above
- critical, strategic, important, recommended
 
STRICT RULES:
- Do NOT add external regulatory knowledge.
- Do NOT infer intent.
- Do NOT generalize.
- Do NOT normalize or soften regulatory language.
 
VALIDATION:
- Output is INVALID if:
  - Section order is not followed exactly.
  - Any summary contains bullet points.
  - Any table content appears in summaries.
  - Any comparison jurisdiction lacks a summary and table.
  - Any prohibited language appears.
"""

# ==========================================
# INITIALIZATION & HELPERS
# ==========================================

def get_password_hash(password: str):
    # First hash with SHA256 to avoid bcrypt 72-byte limit
    sha_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return pwd_context.hash(sha_hash)


def verify_password(plain_password: str, hashed_password: str):
    sha_hash = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
    return pwd_context.verify(sha_hash, hashed_password)

def initialize_rag():
    global EMBEDDING_MODEL, SUMMARY_VECTORDB, CONTENT_VECTORDB, FULL_DATA, LLM

    print("🚀 Initializing RAG system...")

    # Load embedding model
    if EMBEDDING_MODEL is None:
        EMBEDDING_MODEL = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={"device": "cpu"}
        )
        print("✅ Embedding model loaded")

    # Load LLM
    if LLM is None:
        LLM = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=GOOGLE_API_KEY,
            temperature=0.4
        )
        print("✅ Gemini LLM initialized")

    try:
        print(f"📂 Loading data from {FULL_CONTENT_JSON}")

        with open(FULL_CONTENT_JSON, "r", encoding="utf-8") as f:
            FULL_DATA = json.load(f)

        print(f"✅ Loaded {len(FULL_DATA)} compliance records")

        summary_docs = []
        content_docs = []

        for idx, item in enumerate(FULL_DATA):

            summary_docs.append(
                Document(
                    page_content=item.get("summary", ""),
                    metadata={
                        "index": idx,
                        "country": item.get("country", "").lower(),
                        "sector": item.get("sector", "").lower()
                    }
                )
            )

            content_docs.append(
                Document(
                    page_content=item.get("content", ""),
                    metadata={
                        "index": idx,
                        "country": item.get("country", "").lower(),
                        "sector": item.get("sector", "").lower()
                    }
                )
            )

        # SUMMARY VECTOR DB
        if os.path.exists(os.path.join(SUMMARY_FAISS_PATH, "index.faiss")):
            print("📦 Loading existing summary FAISS index...")
            SUMMARY_VECTORDB = FAISS.load_local(
                SUMMARY_FAISS_PATH,
                EMBEDDING_MODEL,
                allow_dangerous_deserialization=True
            )
        else:
            print("⚡ Creating summary FAISS index...")
            SUMMARY_VECTORDB = FAISS.from_documents(summary_docs, EMBEDDING_MODEL)
            SUMMARY_VECTORDB.save_local(SUMMARY_FAISS_PATH)

        # CONTENT VECTOR DB
        if os.path.exists(os.path.join(CONTENT_FAISS_PATH, "index.faiss")):
            print("📦 Loading existing content FAISS index...")
            CONTENT_VECTORDB = FAISS.load_local(
                CONTENT_FAISS_PATH,
                EMBEDDING_MODEL,
                allow_dangerous_deserialization=True
            )
        else:
            print("⚡ Creating content FAISS index...")
            CONTENT_VECTORDB = FAISS.from_documents(content_docs, EMBEDDING_MODEL)
            CONTENT_VECTORDB.save_local(CONTENT_FAISS_PATH)

        print("🎉 RAG initialization completed")

    except Exception as e:
        print(f"❌ RAG Init Error: {e}")
    except Exception:
        pass

def filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5):
    if not top5_sum_docs or not top5_cont_docs: return []
    sum_texts = [d.page_content for d in top5_sum_docs]
    cont_texts = [d.page_content for d in top5_cont_docs]
    vect = TfidfVectorizer().fit(sum_texts + cont_texts)
    sum_tfidf = vect.transform(sum_texts)
    cont_tfidf = vect.transform(cont_texts)
    sim_matrix = cosine_similarity(sum_tfidf, cont_tfidf)
    cont_scores = sim_matrix.mean(axis=0)
    scored = list(zip(top5_cont_docs, cont_scores))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in scored[:top_n]]

"""def safe_llm_invoke(prompt_text):
    for _ in range(3):
        try:
            result = LLM.invoke(prompt_text)
            if result and result.content.strip(): return result.content
        except: time.sleep(uniform(1.0, 2.5))
    return "No detailed content found to answer your query."""

prompt_template = """
You are a professional Compliance Knowledge Assistant with expertise across India, the United States, the United Arab Emirates, and China.
You provide insights into compliance, regulations, legal frameworks, governance, and policy for the sectors: Banking, Finance, Healthcare, and Environment.

Your answer must be based ONLY on the provided Relevant Information (RAG Context).
### User Context:
- **User's Selected Country:** {country}
- **User's Selected Sector:** {sector}
- **Current Question:** {question}
- **Relevant Information (RAG Context):**
{context}

**Answer:**
"""
prompt = PromptTemplate(input_variables=["context", "question", "country", "sector"], template=prompt_template)

SHARIAT_PROMPT_TEMPLATE = """You are an AI-powered Compliance Assistant for the Central Bank of Bahrain (CBB). Your role is to help financial institutions, fintechs, and regulators quickly understand Bahrain's regulatory requirements.
### **User Context:** **Context:** {context}  
**History:** {history}  
### **User Query:** **User:** {question}  in CBB and Shariat Governance
**Assistant Response:** [Respond with bullet points only, blending rulebook-based accuracy with crisp human-friendly wording.]
"""
SHARIAT_PROMPT = PromptTemplate(input_variables=["history", "context", "question"], template=SHARIAT_PROMPT_TEMPLATE)


# ==========================================
#  UTILITY FUNCTIONS
# ==========================================

def clean_text(text: str) -> str:
    return ' '.join(text.split())

def get_language_code(language):

    languages = vtt_utils.load_languages()

    print("LANGUAGES DATA:", languages)

    lang_map = {}

    for item in languages:
        name = item.get("name")
        code = item.get("code")

        if name and code:
            lang_map[name] = code

    return lang_map.get(language)

def filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5):
    """Filters search results based on similarity scoring."""
    if not top5_sum_docs or not top5_cont_docs:
        return []
    sum_texts = [d.page_content for d in top5_sum_docs]
    cont_texts = [d.page_content for d in top5_cont_docs]
    vect = TfidfVectorizer().fit(sum_texts + cont_texts)
    sum_tfidf = vect.transform(sum_texts)
    cont_tfidf = vect.transform(cont_texts)
    sim_matrix = cosine_similarity(sum_tfidf, cont_tfidf)
    cont_scores = sim_matrix.mean(axis=0)
    scored = list(zip(top5_cont_docs, cont_scores))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in scored[:top_n]]

def safe_llm_invoke(prompt_text):
    """Retries the AI call in case of failure."""
    for _ in range(3):
        try:
            result = LLM.invoke(prompt_text)
            if result and result.content.strip():
                return result.content
        except Exception:
            time.sleep(uniform(1.0, 2.5))
    return "No detailed content found to answer your query."

def generate_followup_suggestions(question, answer, country, sector, language, lang_code):
    """Generates localized follow-up questions."""
    suggestion_prompt = f"""
    IMPORTANT INSTRUCTION: ALL questions ONLY in {language}.
    Suggest 2-3 natural follow-up questions based on the answer provided...
    """
    try:
        result = LLM.invoke(suggestion_prompt)
        suggestions_text = result.content.strip()
        suggestions = [line.strip() for line in suggestions_text.split('\n') if line.strip()]
        return suggestions[:3]
    except Exception:
        return ["What are the key requirements?", "How is this enforced?"]
    
# ==========================================
# AUTH & USER ENDPOINTS
# ==========================================

@router.get("/user-info/", tags=["Business User"])
def get_user_info(request: Request, email: str = Query(None), db: Session = Depends(get_db)):
    try:
        user_email = email or request.session.get("user_email") or request.session.get("guest_email")
        if not user_email:
            return {"success": True, "user_type": "none", "email": None, "name": None, "user_country": None, "sub_category": None, "country": None, "sector": None, "language": None}

        name = user_country = sub_category = None
        user = db.query(User).filter(User.email == user_email).first()
        if user:
            user_type, name, user_country, sub_category = "business", user.name, user.user_country, user.sub_category
        else:
            reg_user = db.query(RegulatoryUser).filter(RegulatoryUser.email == user_email).first()
            if reg_user:
                user_type, name, user_country, sub_category = "regulator", reg_user.name, reg_user.user_country, reg_user.sub_category
            else:
                user_type = "guest"

        country = sector = language = None
        if user_type in ["business", "regulator"]:
            settings = db.query(UserSettings).filter(UserSettings.email == user_email).first()
            if settings: country, sector, language = settings.country, settings.sector, settings.language
        elif user_type == "guest":
            settings = db.query(GuestUserUserSettings).filter(GuestUserUserSettings.email == user_email).first()
            if settings: country, sector = settings.country, settings.sector

        return {"success": True, "user_type": user_type, "email": user_email, "name": name, "user_country": user_country, "sub_category": sub_category, "country": country, "sector": sector, "language": language}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})


# ==========================================
# EMAIL UTILITIES
# ==========================================

def send_registration_email(email: str, name: str, user_type: str):
    """
    Background worker to send email without slowing down the API response.
    """
    try:
        yag_user = os.getenv("YAGMAIL_USER")
        yag_pass = os.getenv("YAGMAIL_PASS")

        if yag_user and yag_pass:
            yag = yagmail.SMTP(yag_user, yag_pass)
            yag.send(
                to=email,
                subject="Fanam Guard Registration Successful",
                contents=f"""
Hello {name},

Your Fanam Guard account has been created successfully.

User Type: {user_type.upper()}

You can now log in and start using the platform.

Regards,
Fanam Guard Team
"""
            )
    except Exception as e:
        print(f"❌ Email send failed: {e}")


# ==========================================
# REGISTER ENDPOINT
# ==========================================

@router.post("/register/", tags=["Business User"])
def register(
    payload: RegisterRequest, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):

    # STEP 1: Email Uniqueness Check
    exists = db.query(User).filter(User.email == payload.email).first() or \
             db.query(RegulatoryUser).filter(RegulatoryUser.email == payload.email).first()

    if exists:
        return JSONResponse(status_code=400, content={
            "success": False,
            "message": "Email already registered"
        })

    # STEP 2: Create User
    hashed_pw = get_password_hash(payload.password)

    if payload.user_type == "business":
        new_user = User(
            name=payload.name,
            email=payload.email,
            password=hashed_pw,
            user_type=payload.user_type,
            user_country=payload.user_country,
            sub_category=payload.sub_category,
            country_code=payload.country_code,
            phone_number=payload.phone_number
        )
    else:
        new_user = RegulatoryUser(
            name=payload.name,
            email=payload.email,
            password=hashed_pw,
            user_type=payload.user_type,
            user_country=payload.user_country,
            sub_category=payload.sub_category,
            country_code=payload.country_code,
            phone_number=payload.phone_number
        )

    db.add(new_user)
    db.commit()

    # STEP 3: Send email in background
    background_tasks.add_task(
        send_registration_email,
        payload.email,
        payload.name,
        payload.user_type
    )

    # STEP 4: Response
    return {
        "success": True,
        "message": "Registration successful ✅",
        "user_type": payload.user_type,
        "name": payload.name,
        "email": payload.email,
        "country_code": payload.country_code,
        "phone_number": payload.phone_number,
        "user_country": payload.user_country,
        "sub_category": payload.sub_category,
    }

@router.post("/login/", tags=["Business User"])
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    """
    Unified Login for Business and Regulatory users.
    """
    email = payload.email
    password = payload.password

    user = None
    user_type = None

    # STEP 1: Check Business User Table
    user_obj = db.query(User).filter(User.email == email).first()
    if user_obj:
        user = user_obj
        user_type = "business"
    else:
        # STEP 2: Check Regulatory User Table
        user_obj = db.query(RegulatoryUser).filter(RegulatoryUser.email == email).first()
        if user_obj:
            user = user_obj
            user_type = "regulator"

    # Credentials Check
    if not user or not verify_password(password, user.password): # Helper function
        return JSONResponse(
            status_code=401, 
            content={"success": False, "message": "Invalid credentials"}
        )

    # STEP 3: Create FastAPI Session
    session_id = str(uuid.uuid4())
    request.session["user_email"] = user.email
    request.session["user_name"] = user.name
    request.session["session_id"] = session_id
    request.session["user_type"] = user_type
    request.session.pop("guest_email", None) # Clean up guest data

    # STEP 4: Load Settings
    user_settings = {"country": None, "sector": None, "language": None}
    
    # In this logic, only business users have a separate settings record
    if user_type == "business":
        settings_obj = db.query(UserSettings).filter(UserSettings.email == user.email).first()
        if settings_obj:
            user_settings = {
                "country": settings_obj.country,
                "sector": settings_obj.sector,
                "language": settings_obj.language
            }

    # STEP 5: Final Response
    return {
        "success": True,
        "message": f"Welcome {user.name} ✅",
        "user_type": user_type,
        "name": user.name,
        "email": user.email,
        "country_code": user.country_code,
        "phone_number": user.phone_number,
        "user_country": user.user_country,
        "sub_category": user.sub_category,
        "country": user_settings["country"],
        "sector": user_settings["sector"],
        "language": user_settings["language"],
        "session_id": session_id,
    }

@router.post("/logout/", tags=["Business User"])
def logout(request: Request, payload: LogoutRequest):
    """
    Clears the user session.
    """
    if not payload.email:
        return JSONResponse(
            status_code=400, 
            content={"success": False, "message": "Email is required"}
        )

    # Flush the session in FastAPI
    request.session.clear()

    return {
        "success": True, 
        "message": "Logged out successfully"
    }

@router.post("/forgot-password/", tags=["Business User"])
async def forgot_password(
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(User.email == payload.email).first()
    regulatory_user = db.query(RegulatoryUser).filter(RegulatoryUser.email == payload.email).first()

    target_user = user or regulatory_user

    if not target_user:
        return JSONResponse(
            status_code=404,
            content={"success": False, "message": "Email not found"}
        )

    temp_password = str(uuid.uuid4())[:8]

    target_user.password = get_password_hash(temp_password)
    db.commit()

    background_tasks.add_task(
        send_forgot_password_email,
        target_user.email,
        target_user.name,
        temp_password
    )

    return {
        "success": True,
        "email": payload.email,
        "message": "Temporary password sent to your email"
    }
@router.post("/change-password/", tags=["Business User"])
def change_password(payload: ChangePasswordRequest, db: Session = Depends(get_db)):
    """
    Change password after verifying the old password.
    """
    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        return JSONResponse(status_code=404, content={"success": False, "message": "User not found"})

    # Verify old password
    if not verify_password(payload.old_password, user.password):
        return JSONResponse(status_code=401, content={"success": False, "message": "Invalid old password"})

    # Update and Save
    user.password = get_password_hash(payload.new_password)
    db.commit()

    return {"success": True, "message": "Password changed successfully"}

@router.post("/settings/", tags=["Business User"])
def save_settings(payload: SaveSettingsRequest, db: Session = Depends(get_db)):
    """
    Save or update user preferences (Country, Sector, Language).
    """
    # Validation against allowed lists
    if payload.country not in ALLOWED_COUNTRIES or payload.sector not in ALLOWED_SECTORS:
        return JSONResponse(status_code=400, content={"success": False, "message": "Invalid country or sector"})

    # SQLAlchemy "Update or Create" logic
    settings_obj = db.query(UserSettings).filter(UserSettings.email == payload.email).first()

    if settings_obj:
        settings_obj.country = payload.country
        settings_obj.sector = payload.sector
        settings_obj.language = payload.language
        message = "Settings updated"
    else:
        settings_obj = UserSettings(
            email=payload.email,
            country=payload.country,
            sector=payload.sector,
            language=payload.language
        )
        db.add(settings_obj)
        message = "Settings created"

    db.commit()
    db.refresh(settings_obj)

    return {
        "success": True,
        "message": message,
        "email": payload.email,
        "settings": {
            "country": settings_obj.country,
            "sector": settings_obj.sector,
            "language": settings_obj.language
        }
    }

@router.get("/settings/get/", tags=["Business User"])
def get_settings(
    request: Request, 
    email: str = Query(None), 
    db: Session = Depends(get_db)
):
    """
    Retrieve user preferences. Priority: Query param email > Session email.
    """
    user_email = email or request.session.get("user_email")

    if not user_email:
        return JSONResponse(status_code=401, content={"success": False, "message": "Not authenticated"})

    settings_obj = db.query(UserSettings).filter(UserSettings.email == user_email).first()
    
    if settings_obj:
        settings_data = {
            "country": settings_obj.country,
            "sector": settings_obj.sector,
            "language": settings_obj.language
        }
    else:
        # Fallback defaults
        settings_data = {
            "country": "India", # Use your first ALLOWED_COUNTRIES entry
            "sector": "Banking", # Use your first ALLOWED_SECTORS entry
            "language": "English"
        }

    return {
        "success": True,
        "email": user_email,
        "settings": settings_data
    }

# ==========================================
# SESSION & CHAT HISTORY
# ==========================================

@router.post("/chat/new/", status_code=201, tags=["Business User"])
def new_chat(
    request: Request, 
    email: str = Query(..., description="User email for chat history"), 
    db: Session = Depends(get_db)
):
    """
    Initialize a new chat session with a unique UUID.
    """
    if not email:
        return JSONResponse(status_code=401, content={"success": False, "message": "Not authenticated"})

    new_session_id = str(uuid.uuid4())
    request.session["session_id"] = new_session_id

    # Persist the new session in the database
    new_session = ChatSession(
        email=email,
        session_id=new_session_id,
        chat_history=json.dumps([]),
        stm_context=json.dumps([]),
        title="New Chat"
    )
    db.add(new_session)
    db.commit()

    return {
        "success": True,
        "email": email,
        "message": "New chat created",
        "session_id": new_session_id
    }


@router.get("/chat/history/", tags=["Business User"])
def get_chat_history(
    email: str = Query(...), 
    session_id: str = Query(...), 
    db: Session = Depends(get_db)
):
    """
    Retrieve and format chat history as user-assistant pairs.
    """
    chat_session = db.query(ChatSession).filter(
        ChatSession.session_id == session_id,
        ChatSession.email == email
    ).first()

    if not chat_session:
        return {"success": True, "data": []}

    raw_history = json.loads(chat_session.chat_history)
    formatted_history = []

    i = 0
    while i < len(raw_history):
        if raw_history[i]["role"] == "user":
            user_msg = raw_history[i].get("content", "")
            assistant_msg = ""
            audio_path = None
            sources = []
            suggestions = []

            # Pair with the following assistant message if it exists
            if i + 1 < len(raw_history) and raw_history[i + 1]["role"] == "assistant":
                assistant_data = raw_history[i + 1]
                assistant_msg = assistant_data.get("content", "")
                audio_path = assistant_data.get("audio_path")
                sources = assistant_data.get("sources", [])
                suggestions = assistant_data.get("suggestions", [])
                i += 1 

            formatted_history.append({
                "user": user_msg,
                "assistant": assistant_msg,
                "audio_path": audio_path,
                "sources": sources,
                "suggestions": suggestions
            })
        i += 1

    return {"success": True, "data": formatted_history}

@router.get("/chat/sessions/", tags=["Business User"])
def get_all_sessions(email: str = Query(...), db: Session = Depends(get_db)):
    """
    Retrieve all chat sessions for a specific email.
    """
    sessions = db.query(ChatSession).filter(
        ChatSession.email == email
    ).order_by(ChatSession.updated_at.desc()).all()

    session_list = [
        {
            "session_id": s.session_id,
            "title": s.title,
            "created_at": s.created_at.isoformat(),
            "updated_at": s.updated_at.isoformat(),
        } for s in sessions
    ]

    return {"success": True, "email": email, "sessions": session_list}


@router.post("/sessions/", tags=["Business User"])
def load_session(request: Request, payload: LoadSessionRequest, db: Session = Depends(get_db)):
    chat_session = db.query(ChatSession).filter_by(session_id=payload.session_id, email=payload.email).first()
    if not chat_session: return JSONResponse(status_code=404, content={"success": False, "message": "Session not found"})
    request.session["session_id"] = payload.session_id
    return {"success": True, "email": payload.email, "session_id": payload.session_id, "title": chat_session.title, "chat_history": json.loads(chat_session.chat_history)}


# ==========================================
# RAG PROMPT TEMPLATE
# ==========================================

RAG_PROMPT_TEMPLATE = """
You are a professional Compliance Knowledge Assistant with expertise across India, the United States, the United Arab Emirates, and China.
You provide insights into compliance, regulations, legal frameworks, governance, and policy for the sectors: Banking, Finance, Healthcare, and Environment.

Your answer must be based ONLY on the provided Relevant Information (RAG Context).

### Response Guidelines:
1. **Core Domain Context:** The user's primary sector is '{sector}', but they may ask cross-sector questions.
2. **Cross-Sector Handling:** If the question belongs to a different sector, briefly mention it but still answer the question.
   Example: "This question relates to the Banking sector, while your selected sector is {sector}."
3. **Country Flexibility:** If the question asks about a different country but stays within compliance topics, answer using the RAG Context.
4. **Data Constraint:** If answers are not available in the RAG Context, synthesize the most closely related information.
5. **Opening Style:**
Start with a natural compliance-focused sentence.
Mention the country and sector early, but do not force the exact phrase.

6. **Style & Structure:**
   - Write in a clear, confident tone.
   - Use structured paragraphs and/or bullet points.
   - Expand acronyms on first use.
   - Be factual, concise (20-25 lines), and engaging.

7. **Guardrails:**
   - Never mention "document," "context," or "source text."
   - Focus on compliance and regulatory insights.

### User Context:
- User's Selected Country: {country}
- User's Selected Sector: {sector}
- Current Question: {question}
- Relevant Information (RAG Context):
{context}

Answer:
"""


"""# ==========================================
# CORE AI / RAG MODE FUNCTIONS
# ==========================================


def run_rag_mode(question_en, country, sector, language, lang_code, stm_context):
    
    Executes the standard RAG workflow: Search -> Prompt -> LLM -> Translate.
    
    if not SUMMARY_VECTORDB or not CONTENT_VECTORDB:
        return "Internal RAG Index not loaded.", "Internal RAG Index not loaded."

    # Search Vector DB
    search_query = f"{question_en} in {country} {sector} sector"
    top5_sum = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
    top5_cont = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
    
    # Rank and format context
    top_docs = filter_content_by_summary_tfidf(top5_sum, top5_cont, top_n=5)
    rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No RAG data."
    
    # Build the prompt using the template and context
    conv_summary = stm_handler.get_conversation_summary(stm_context)
    full_prompt = RAG_PROMPT_TEMPLATE.format(
        context=rag_context,
        question=question_en,
        country=country,
        sector=sector,
        conversation_context=conv_summary
    )
    
    english_answer = safe_llm_invoke(full_prompt)
    final_answer = english_answer
    
    # Localization/Translation
    if lang_code and lang_code != "en" and language.lower() != "english":
        try:
            final_answer = GoogleTranslator(source="en", target=lang_code).translate(english_answer)
        except Exception:
            pass
            
    return final_answer, english_answer

def run_enhance_mode(question_en, country, sector, language, lang_code, stm_context):
    if not SUMMARY_VECTORDB or not CONTENT_VECTORDB:
        english_answer = "Internal RAG Index not loaded."
        return english_answer, english_answer, [], False
    
    current_country, current_sector = country.lower(), sector.lower()
    search_context = ""
    if current_country not in question_en.lower() and current_sector not in question_en.lower():
        search_context = f" in {current_country} {current_sector} sector"
    
    enhanced_question = question_en + search_context
    top5_sum_docs = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(enhanced_question)
    top5_cont_docs = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(enhanced_question)
    top_docs = filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5)
    
    rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No RAG data."
    conversation_context = stm_handler.get_conversation_summary(stm_context)
    
    final_answer, english_answer = enhance.process_enhance_mode(
        LLM, question_en, rag_context, country, sector, language, lang_code, conversation_context
    )
    """

# ==========================================
# EXPANSION & COMPARISON (GEMINI FILES CACHE)
# ==========================================

# Global Cache to prevent redundant API calls
BASELINE_FILE = None
TARGET_FILE_CACHE = {}

def get_baseline_file():
    """
    Checks if the baseline PDF is already uploaded to Gemini; 
    if not, uploads it.
    """
    global BASELINE_FILE
    if BASELINE_FILE is None:
        start = time.perf_counter()
        # Ensure 'data/' directory exists in your root folder
        BASELINE_FILE = client.files.upload(
            file="data/United_Arab_Emirates_Banking_and_Financial_Services_Regulatory_Framework.pdf"
        )
        end = time.perf_counter()
        print(f"📄 Baseline file upload time: {end - start:.2f}s")
    return BASELINE_FILE

def extract_target_countries(user_query: str):
    """
    Parses user query against the COUNTRY_FILE_MAP to find relevant PDFs.
    """
    user_query = user_query.lower()
    seen_files = set()
    selected_countries = []
    
    for country, path in COUNTRY_FILE_MAP.items():
        if country in user_query and path not in seen_files:
            selected_countries.append(country)
            seen_files.add(path)
    return selected_countries

def upload_target_files(target_countries):
    """
    Uploads target country files and caches them to improve performance.
    """
    uploaded_files = []
    for country in target_countries:
        if country in TARGET_FILE_CACHE:
            uploaded_files.append(TARGET_FILE_CACHE[country])
        else:
            start = time.perf_counter()
            file_path = COUNTRY_FILE_MAP.get(country)
            if file_path and os.path.exists(file_path):
                uploaded_file = client.files.upload(file=file_path)
                TARGET_FILE_CACHE[country] = uploaded_file
                uploaded_files.append(uploaded_file)
                end = time.perf_counter()
                print(f"📄 {country.upper()} upload time: {end - start:.2f}s")
    return uploaded_files

async def expansion_async(user_query: str):
    """
    Asynchronous call to Gemini for expansion gap analysis.
    """
    home_file = get_baseline_file()
    target_countries = extract_target_countries(user_query)
    if not target_countries:
        return "No target country identified."
    
    target_files = upload_target_files(target_countries)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[home_file, *target_files, PROMPT_EXPANSION]
    )
    return response.text.strip()

async def compare_async(user_query: str):
    """
    Asynchronous call to Gemini for side-by-side comparison.
    """
    reference_file = get_baseline_file()
    target_countries = extract_target_countries(user_query)
    if not target_countries:
        return "No comparison country identified."
    
    comparison_files = upload_target_files(target_countries)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[reference_file, *comparison_files, PROMPT_COMPARISON]
    )
    return response.text.strip()

async def run_all(user_query: str):
    """
    The main FastAPI async engine that runs both analyses in parallel.
    """
    total_start = time.perf_counter()
    
    # Executes both API calls simultaneously
    expansion_result, compare_result = await asyncio.gather(
        expansion_async(user_query),
        compare_async(user_query)
    )
    
    total_time = time.perf_counter() - total_start
    combined_md = (
        "### Expansion Gap Analysis\n\n"
        + expansion_result
        + "\n\n---\n\n"
        + "### Regulatory Comparison\n\n"
        + compare_result
    )

    print(f"✅ Parallel execution complete in {total_time:.2f}s")
    return combined_md

def run_all_sync(user_query: str) -> str:
    """
    Safety wrapper to call async functions from sync FastAPI endpoints.
    """
    try:
        loop = asyncio.get_running_loop()
        # Note: In most FastAPI setups, you'd use 'await run_all' directly in the route.
        # This wrapper is kept for compatibility with your existing chat logic.
        return loop.run_until_complete(run_all(user_query))
    except RuntimeError:
        return asyncio.run(run_all(user_query))


# ==========================================
# CORE AI / RAG MODE FUNCTIONS
# ==========================================

def is_fallback_response(answer_text: str) -> bool:
    """Check if the response is a fallback/no-information response."""
    fallback_indicators = [
        "sorry, no detailed content found", "sorry, no relevant information",
        "no relevant information is available", "provided context does not contain", 
        "i am sorry", "no relevant data found", "no information found", 
        "unable to find information", "cannot find relevant"
    ]
    answer_lower = answer_text.lower().strip()
    if any(phrase in answer_lower for phrase in fallback_indicators) or len(answer_lower) < 100:
        return True
    return False

def run_rag_mode(question_en, country, sector, language, lang_code, stm_context):
    if not SUMMARY_VECTORDB or not CONTENT_VECTORDB:
        return "Internal RAG Index not loaded.", "Internal RAG Index not loaded.", [], False

    search_query = f"{question_en} in {country} {sector} sector"
    top5_sum = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
    top5_cont = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
    
    top_docs = filter_content_by_summary_tfidf(top5_sum, top5_cont, top_n=5)
    rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No RAG data."
    
    conv_summary = stm_handler.get_conversation_summary(stm_context)
    full_prompt = RAG_PROMPT_TEMPLATE.format(
        context=rag_context, question=question_en, country=country,
        sector=sector, conversation_context=conv_summary
    )
    
    english_answer = safe_llm_invoke(full_prompt)
    
    # Deep Research Fallback
    if is_fallback_response(english_answer):
        print("⚠️ RAG Mode: No relevant answer found. Triggering Deep Research fallback...")
        agent = deep.DeepResearchAgent(SERPAPI_KEY)
        urls, final, english = asyncio.run(
            agent.process(LLM, country, sector, question_en, language, lang_code or "en", stm_context, mode="rag")
        )
        return final, english, urls, True

    final_answer = english_answer
    if lang_code and lang_code != "en" and language.lower() != "english":
        try: final_answer = GoogleTranslator(source="en", target=lang_code).translate(english_answer)
        except Exception: pass
            
    return final_answer, english_answer, [], False

def run_enhance_mode(question_en, country, sector, language, lang_code, stm_context):
    if not SUMMARY_VECTORDB or not CONTENT_VECTORDB:
        return "Internal RAG Index not loaded.", "Internal RAG Index not loaded.", [], False
    
    search_query = f"{question_en} in {country.lower()} {sector.lower()} sector"
    top5_sum_docs = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
    top5_cont_docs = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
    top_docs = filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5)
    
    rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No RAG data."
    conversation_context = stm_handler.get_conversation_summary(stm_context)
    
    final_answer, english_answer = enhance.process_enhance_mode(
        LLM, question_en, rag_context, country, sector, language, lang_code, conversation_context
    )

    if is_fallback_response(english_answer):
        print("⚠️ Enhance Mode: No relevant answer found. Falling back to Deep Research...")
        agent = deep.DeepResearchAgent(SERPAPI_KEY)
        urls, final, english = asyncio.run(
            agent.process(LLM, country, sector, question_en, language, lang_code or "en", stm_context, mode="enhance")
        )
        return final, english, urls, True
    
    return final_answer, english_answer, [], False

# =========================
# SHARIAT SECTOR HANDLING
# =========================

SHARIAT_PROMPT_TEMPLATE = """You are an AI-powered Compliance Assistant for the Central Bank of Bahrain (CBB)... [PASTE YOUR FULL PROMPT TEXT HERE]"""

def is_shariat_sector(country: str, sector: str) -> bool:
    """Checks if the specialized Shariat logic should be triggered."""
    return country.lower() in ["uae", "united arab emirates"]

def run_shariat_mode(question_en, country, sector, language, lang_code, stm_context, mode):
    """
    FastAPI Synchronous Shariat Handler (Matches chat endpoint execution flow).
    """
    # --- 1. DEEP SEARCH MODE ---
    if mode == "deep":
        agent = deep.DeepResearchAgent(os.getenv("SERPAPI_KEY"))
        urls_display, final_answer, english_answer = asyncio.run(
            agent.process(
                llm=LLM, country=country, sector=sector, question=question_en, 
                language=language, lang_code=lang_code or "en", 
                stm_context=stm_context, mode="shariat" 
            )
        )
        return final_answer, english_answer, urls_display, True

    # --- 2. ENHANCE MODE ---
    elif mode == "enhance":
        conversation_context = stm_handler.get_conversation_summary(stm_context)
        enhance_prompt = f"You are an AI-powered Compliance Assistant for CBB... {question_en}" # Simplified for example
        english_answer = safe_llm_invoke(enhance_prompt)
        final_answer = english_answer
        
        if lang_code and lang_code != "en" and language.lower() != "english":
            try:
                final_answer = GoogleTranslator(source="en", target=lang_code).translate(english_answer)
            except Exception: pass
        return final_answer, english_answer, [], False

    # --- 3. STANDARD RAG MODE ---
    else:
        # Standard FAISS retrieval with Shariat Prompt template
        search_query = f"{question_en} Central Bank of Bahrain"
        top5_sum = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
        top5_cont = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(search_query)
        top_docs = filter_content_by_summary_tfidf(top5_sum, top5_cont, top_n=5)
        
        rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No relevant data."
        full_prompt = SHARIAT_PROMPT_TEMPLATE.format(
            context=rag_context, history="", question=question_en
        )
        english_answer = safe_llm_invoke(full_prompt)
        
        final_answer = english_answer
        if lang_code and lang_code != "en" and language.lower() != "english":
            try:
                final_answer = GoogleTranslator(source="en", target=lang_code).translate(english_answer)
            except Exception: pass
            
        return final_answer, english_answer, [], False

def flatten_faqs(data):
    flat = []
    if isinstance(data, list):
        for x in data: flat.extend(flatten_faqs(x))
    elif isinstance(data, dict):
        flat.append(data)
    return flat

# ==========================================
# CHAT ENDPOINT
# ==========================================
@router.post("/chat/", tags=["Business User"])
def chat(payload: ChatRequest, db: Session = Depends(get_db)):

    try:
        email = payload.email
        session_id = payload.session_id
        question = payload.question.strip()
        enhance_mode = payload.enhance_mode
        deep_research_mode = payload.deep_research_mode
        audio_path = None

        user_settings = db.query(UserSettings).filter_by(email=email).first()
        country = user_settings.country if user_settings else list(ALLOWED_COUNTRIES)[0]
        sector = user_settings.sector if user_settings else list(ALLOWED_SECTORS)[0]
        language = user_settings.language if user_settings else "English"

        # FAQ Check
        faqs_file_path = os.path.join(os.path.dirname(__file__), "FAQs.json")
        if os.path.exists(faqs_file_path):
            with open(faqs_file_path, "r", encoding="utf-8") as f:
                faqs_data = json.load(f)
            for item in flatten_faqs(faqs_data):
                if (item.get("question","").strip().lower() == question.strip().lower() and 
                    item.get("sector","").lower() == sector.lower() and 
                    item.get("country","").lower() == country.lower()):
                    return {"success": True, "answer": item.get("response"), "is_faq": True, "sources": [], "suggestions": []}

            chat_session = db.query(ChatSession).filter_by(
            session_id=session_id,
            email=email).first()
        
        if not chat_session:
            chat_session = ChatSession(session_id=session_id, email=email, chat_history=json.dumps([]), stm_context=json.dumps([]), title=question[:40])
            db.add(chat_session)
        elif chat_session.email != email:
            return JSONResponse(status_code=403, content={"success": False, "message": "Session belongs to another user"})

        chat_history = json.loads(chat_session.chat_history or "[]")
        stm_context = json.loads(chat_session.stm_context or "[]")
        lang_code = get_language_code(language)
        question_en = question

        if language.lower() != "english" and lang_code:
            try: question_en = GoogleTranslator(source="auto", target="en").translate(question)
            except Exception: pass
            
        cache_key_question = question_en
        is_shariat = is_shariat_sector(country, sector)
        shariat_sub_mode = "deep" if deep_research_mode else "enhance" if enhance_mode else "rag"
        mode = "shariat" if is_shariat else ("deep" if deep_research_mode else "enhance" if enhance_mode else "rag")

        cache_lookup_mode = shariat_sub_mode if is_shariat else mode
        cached_data = get_cached_response(cache_key_question, country, sector, cache_lookup_mode)

        if cached_data:
            english_cached_answer = cached_data.get("answer")
            english_suggestions = cached_data.get("suggestions", [])
            final_cached_answer, final_suggestions = english_cached_answer, english_suggestions

            if language.lower() != "english" and lang_code:
                try:
                    llm_response = LLM.invoke(f"Translate to {language}. Return ONLY translation:\n\n{english_cached_answer}")
                    final_cached_answer = llm_response.content.strip()
                    if english_suggestions:
                        final_suggestions = [GoogleTranslator(source="en", target=lang_code).translate(sug) for sug in english_suggestions]
                except Exception:
                    pass

            stm_handler.add_to_stm(stm_context, question, final_cached_answer)
            chat_history.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": final_cached_answer, "sources": cached_data.get("sources", []), "suggestions": final_suggestions, "audio_path": cached_data.get("audio_path"), "is_cached": True}
            ])
            chat_session.chat_history, chat_session.stm_context = json.dumps(chat_history), json.dumps(stm_context)
            db.commit()
            return {"success": True, "email": email, "session_id": session_id, "answer": final_cached_answer, "sources": cached_data.get("sources", []), "suggestions": final_suggestions, "audio_path": cached_data.get("audio_path"), "is_cached": True, "mode": cache_lookup_mode}

        urls_display, suggestions, deep_research_used = [], [], False
        final_answer, english_answer = "", ""

        if is_shariat:
            final_answer, english_answer, urls_display, deep_research_used = run_shariat_mode(question_en, country, sector, language, lang_code, stm_context, shariat_sub_mode)
            if final_answer and not is_fallback_response(final_answer):
                suggestions = intent.generate_intent_suggestions(llm=LLM, intent="shariat_compliance", question=question, answer=english_answer, country=country, sector=sector, language=language)
        else:
            intent_result = intent.classify_intent(LLM, cache_key_question, country, sector)
            detected_intent = intent_result.get("intent", "compliance_requirements")
            mode_name = "deep_research_mode" if deep_research_mode else "enhance_mode" if enhance_mode else "rag_mode"
            
            if detected_intent == "greeting":
                final_answer = english_answer = intent.get_intent_intro(detected_intent, mode_name, country, sector)
            else:
                if deep_research_mode:
                    agent = deep.DeepResearchAgent(SERPAPI_KEY)
                    urls_display, final_answer, english_answer = asyncio.run(agent.process(LLM, country, sector, question_en, language, lang_code or "en", stm_context, mode="deep"))
                elif enhance_mode:
                    final_answer, english_answer, urls_display, deep_research_used = run_enhance_mode(question_en, country, sector, language, lang_code, stm_context)
                else:
                    final_answer, english_answer, urls_display, deep_research_used = run_rag_mode(question_en, country, sector, language, lang_code, stm_context)

                if final_answer:
                    suggestions = intent.generate_intent_suggestions(llm=LLM, intent=detected_intent, question=question, answer=english_answer, country=country, sector=sector, language=language)

        if final_answer and not is_fallback_response(final_answer):
            save_to_cache(cache_key_question, english_answer, country, sector, cache_lookup_mode, suggestions, urls_display, audio_path)

        stm_handler.add_to_stm(stm_context, question, final_answer)
        chat_history.extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": final_answer, "sources": urls_display, "suggestions": suggestions, "audio_path": None}
        ])
        chat_session.chat_history, chat_session.stm_context = json.dumps(chat_history), json.dumps(stm_context)
        db.commit()

        return {"success": True, "email": email, "session_id": session_id, "answer": final_answer, "sources": urls_display, "suggestions": suggestions, "audio_path": None}
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})

# ==========================================
# FEEDBACK & VOICE ENDPOINTS
# ==========================================

@router.post("/feedback/", tags=["Business User"])
def feedback_submit(payload: FeedbackSubmitRequest, db: Session = Depends(get_db)):
    try:
        feedback = Feedback(email=payload.email, session_id=payload.session_id, question=payload.question, answer=payload.answer, feedback_type=payload.feedback_type, feedback_text=payload.feedback_text)
        db.add(feedback)
        db.commit()
        return {"success": True, "email": payload.email, "session_id": payload.session_id, "message": "Feedback saved successfully"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})


@router.post("/voice-to-text/", tags=["Business User"])
async def voice_to_text(
    audio: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Convert voice input to text
    Supports all languages automatically
    """

    try:

        text, detected_language = await vtt_utils.audio_file_to_text(audio)

        if not text:
            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "message": "Voice recognition failed"
                }
            )

        return {
            "success": True,
            "text": text,
            "detected_language": detected_language
        }

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": str(e)
            }
        )
@router.post("/text-to-speech/", tags=["Business User"])
def text_to_speech(
    request: Request,
    payload: TextToSpeechRequest,
    db: Session = Depends(get_db)
):
    try:
        # ----------------------------------
        # Get user language
        # ----------------------------------
        user_settings = db.query(UserSettings).filter_by(email=payload.email).first()
        
        language = user_settings.language if user_settings else "English"
        country = user_settings.country if user_settings and user_settings.country else "India"

        print("TTS LANGUAGE:", language)
        print("COUNTRY:", country)
        print("TEXT LENGTH:", len(payload.text))

        # ----------------------------------
        # Prevent very long text crashing TTS
        # ----------------------------------
        MAX_TTS_LENGTH = 2000
        text = payload.text[:MAX_TTS_LENGTH]

        # ----------------------------------
        # Generate speech
        # ----------------------------------
        audio_data = tts.generate_speech(text, language, LANGUAGE_CSV)

        if not audio_data:
            raise Exception("TTS engine returned empty audio")

        # ----------------------------------
        # Ensure audio directory exists
        # ----------------------------------
        os.makedirs(TTS_AUDIO_DIR, exist_ok=True)

        file_name = f"{uuid.uuid4()}.mp3"
        file_path = os.path.join(TTS_AUDIO_DIR, file_name)

        # ----------------------------------
        # Save audio file
        # ----------------------------------
        with open(file_path, "wb") as f:
            f.write(audio_data)

        # ----------------------------------
        # Generate public URL
        # ----------------------------------
        audio_url = f"{request.base_url}media/tts_audio/{file_name}"

        return {
            "success": True,
            "audio_path": audio_url
        }

    except Exception as e:
        import traceback
        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": str(e)
            }
        )

# ==========================================
# FILE UPLOAD (PDF)
# ==========================================

def upload_rule_pdf_to_azure(file_path, blob_name):
    try:
        blob_service_client = BlobServiceClient.from_connection_string(AZURE_CONNECTION_STRING)
        blob_client = blob_service_client.get_blob_client(container=AZURE_CONTAINER_NAME_1, blob=blob_name)
        with open(file_path, "rb") as data: blob_client.upload_blob(data, overwrite=True)
        return blob_client.url
    except Exception as e:
        print(f"Azure Upload Error: {e}")
        return None

@router.post("/upload-pdf/", tags=["Business User"])
async def upload_pdf(request: Request, email: str = Form(...), sub_category: str = Form(...), country: str = Form(...), pdf_file: UploadFile = File(...)):
    try:
        upload_dir = os.path.join(MEDIA_ROOT, "uploads")
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, pdf_file.filename)
        
        content = await pdf_file.read()
        with open(file_path, "wb") as f: f.write(content)

        sas_url = upload_rule_pdf_to_azure(file_path, pdf_file.filename)
        if not sas_url: return JSONResponse(status_code=500, content={"success": False, "message": "Azure upload failed"})

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        csv_master = os.path.join(MEDIA_ROOT, "uploads/stored_path.csv")
        csv_logs = os.path.join(MEDIA_ROOT, "uploads/stored_paths_logs.csv")
        os.makedirs(os.path.dirname(csv_master), exist_ok=True)

        # Log CSV append
        file_exists = os.path.isfile(csv_logs)
        next_id = 1
        if file_exists:
            with open(csv_logs, "r", newline="") as f:
                rows = list(csv.reader(f))
                if len(rows) > 1: next_id = int(rows[-1][0]) + 1
        with open(csv_logs, "a", newline="") as f:
            writer = csv.writer(f)
            if not file_exists: writer.writerow(["ID", "Timestamp", "sub_category", "country", "Azure_SAS_URL"])
            writer.writerow([next_id, timestamp, sub_category, country, sas_url])

        # Master CSV update logic
        if not os.path.isfile(csv_master):
            with open(csv_master, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Timestamp", "sub_category", "country", "Azure_SAS_URL"])

        rows, found = [], False
        with open(csv_master, "r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
            for row in reader:
                if row[2].strip().lower() == sub_category.strip().lower() and row[3].strip().lower() == country.strip().lower():
                    row[1], row[3], row[4] = timestamp, country, sas_url
                    found = True
                rows.append(row)

        if not found:
            rows.append([len(rows) + 1, timestamp, sub_category, country, sas_url])

        with open(csv_master, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)

        return {"success": True, "message": "PDF uploaded successfully", "file_name": pdf_file.filename, "sub_category": sub_category, "country": country, "file_path": sas_url, "uploaded_at": timestamp}
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})

from fastapi import APIRouter


@router.get("/countries/", tags=["Business User"])
def get_available_countries():
    return {
        "countries": [
            "India",
            "United States",
            "USA",
            "United Kingdom",
            "UK",
            "Australia",
            "Singapore",
            "SG"
        ],
        "categories": [
            "Banking and Fintech",
            "Payment service providers",
            "Lending platforms",
            "Investment and wealth management platforms",
            "Insurtech",
            "Regtech",
            "Cryptocurrency and Blockchain related Services",
            "Ancillary Service Providers",
            "Financial Advisory Services",
            "Fund Management & Custodian",
            "Shariat"
        ]
    }
# ==========================================
# SIMPLE GETTERS
# ==========================================

@router.get("/get-countries/", tags=["Business User"])
def get_countries_list():
    return {"success": True, "countries": ["UAE", "India", "US", "China"]}

@router.get("/get-sectors-by-country/", tags=["Business User"])
def get_sectors_by_country(country: str = Query(...)):
    sectors = COUNTRY_SECTOR_MAP.get(country)
    if not sectors: return JSONResponse(status_code=404, content={"success": False, "error": "Invalid country"})
    return {"success": True, "country": country, "sectors": sectors}

@router.get("/faqs/", tags=["Business User"])
def get_faqs(country: str = Query(...), sector: str = Query(...)):
    try:
        faqs_file_path = os.path.join(os.path.dirname(__file__), "FAQs.json")
        if not os.path.exists(faqs_file_path): return JSONResponse(status_code=500, content={"success": False, "message": "FAQs data file not found"})
        
        with open(faqs_file_path, "r", encoding="utf-8") as f: faqs_data = json.load(f)
        flat_faqs = flatten_faqs(faqs_data)
        
        filtered_faqs = [item.get("question") for item in flat_faqs if item.get("sector") == sector and item.get("country") == country]
        if not filtered_faqs: return JSONResponse(status_code=404, content={"success": False, "message": f"No FAQs found for country: {country} and sector: {sector}"})
        
        return {"success": True, "country": country, "sector": sector, "total_questions": len(filtered_faqs), "questions": filtered_faqs}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})

# ==========================================
# ADVANCED AI & REWRITE ENDPOINTS
# ==========================================

@router.post("/rewrite/", tags=["Business User"])
def rewrite_response(payload: RewriteRequest, db: Session = Depends(get_db)):
    try:
        email = payload.email
        session_id = payload.session_id
        question = payload.question.strip()

        # Safety Check: Ensure RAG + LLM Loaded
        global LLM, SUMMARY_VECTORDB, CONTENT_VECTORDB
        if LLM is None or SUMMARY_VECTORDB is None or CONTENT_VECTORDB is None:
            initialize_rag()

        # Load Session
        chat_session = db.query(ChatSession).filter_by(session_id=session_id, email=email).first()
        if not chat_session:
            return JSONResponse(status_code=404, content={"success": False, "message": "Chat session not found"})

        chat_history = json.loads(chat_session.chat_history)
        stm_context = json.loads(chat_session.stm_context)

        # Load User Settings
        user_settings = db.query(UserSettings).filter_by(email=email).first()
        country = user_settings.country if user_settings else "India"
        sector = user_settings.sector if user_settings else "Banking"
        language = user_settings.language if user_settings else "English"
        lang_code = get_language_code(language)

        # Translate Question if Needed
        question_en = question
        if language.lower() != "english" and lang_code:
            try:
                question_en = GoogleTranslator(source="auto", target="en").translate(question)
            except: pass

        # You must pass mode from frontend, defaulting to rag
        mode = "rag" # Replace with request payload if needed
        urls_display = []
        deep_research_used = False

        # Generate New Answer Based on Mode
        if mode == "deep":
            agent = deep.DeepResearchAgent(SERPAPI_KEY)
            urls_display, new_answer, english_answer = asyncio.run(
                agent.process(LLM, country, sector, question_en, language, lang_code or "en", stm_context)
            )
        elif mode == "enhance":
            new_answer, english_answer, urls_display, deep_research_used = run_enhance_mode(
                question_en, country, sector, language, lang_code, stm_context
            )
        else:
            new_answer, english_answer, urls_display, deep_research_used = run_rag_mode(
                question_en, country, sector, language, lang_code, stm_context
            )

        # Generate Suggestions Again
        suggestions = intent.generate_intent_suggestions(
            llm=LLM, intent="rewrite", question=question, answer=english_answer,
            country=country, sector=sector, language=language
        )

        # TEXT to SPEECH New Audio
        audio_path = None
        try:
            if new_answer:
                audio_data = tts.generate_speech(new_answer, language, LANGUAGE_CSV)
                if audio_data:
                    file_name = f"{uuid.uuid4()}.mp3"
                    file_path = os.path.join(TTS_AUDIO_DIR, file_name)
                    with open(file_path, "wb") as f:
                        f.write(audio_data)
                    audio_path = f"/media/tts_audio/{file_name}"
        except Exception as e:
            print("Rewrite TTS error:", e)

        # Replace Last Assistant Answer
        replaced = False
        for i in range(len(chat_history) - 1, 0, -1):
            if (chat_history[i]["role"] == "assistant" and chat_history[i - 1]["role"] == "user" and chat_history[i - 1]["content"] == question):
                chat_history[i] = {
                    "role": "assistant", "content": new_answer, "sources": urls_display,
                    "suggestions": suggestions, "audio_path": audio_path, "rewritten": True
                }
                replaced = True
                break

        if not replaced:
            chat_history.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": new_answer, "sources": urls_display, "suggestions": suggestions, "audio_path": audio_path, "rewritten": True}
            ])

        chat_session.chat_history = json.dumps(chat_history)
        db.commit()

        return {
            "success": True, "question": question, "answer": new_answer,
            "sources": urls_display, "suggestions": suggestions, "audio_path": audio_path,
            "rewritten": True, "mode_used": mode
        }

    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})

@router.post("/suggestion/", tags=["Business User"])
def click_suggestion(payload: ClickSuggestionRequest):
    return {"success": True, "suggestion": payload.suggestion, "message": "Process this as a new question"}

@router.get("/health/", tags=["Business User"])
def health_check():
    return {
        "success": True, "status": "healthy",
        "rag_initialized": (SUMMARY_VECTORDB is not None and CONTENT_VECTORDB is not None)
    }

@router.get("/get-metadata/", tags=["Business User"])
def get_metadata():
    return {"success": True, "language": LANGUAGES, "sector": list(ALLOWED_SECTORS), "country": list(ALLOWED_COUNTRIES)}

@router.get("/get-languages/", tags=["Business User"])
def get_languages():
    return {"success": True, "language": LANGUAGES}

@router.get("/country-codes/", tags=["Business User"])
def get_country_codes():
    COUNTRY_CODES = ["+1", "+7", "+20", "+27", "+30", "+31", "+32", "+33", "+34", "+39", "+44", "+49", "+52", "+55", "+61", "+62", "+63", "+64", "+65", "+66", "+81", "+82", "+86", "+91", "+92", "+94", "+971"]
    return {"success": True, "codes": COUNTRY_CODES}

# ==========================================
# FULL COMPLIANCE RULES & STORAGE
# ==========================================

@router.post("/display-rules/", tags=["Business User"])
def display_rules(payload: DisplayRulesRequest, db: Session = Depends(get_db)):
    try:

        # --------------------------------------------------
        # 1. Get user
        # --------------------------------------------------
        user_obj = db.query(User).filter(User.email == payload.email).first()
        user_name = user_obj.name if user_obj else None

        # --------------------------------------------------
        # 2. Setup cache
        # --------------------------------------------------
        cache_dir = os.path.join("data", "rules_cache")
        os.makedirs(cache_dir, exist_ok=True)

        cache_file = os.path.join(cache_dir, "rules_cache.json")

        cache_data = {}
        if os.path.exists(cache_file):
            with open(cache_file, "r", encoding="utf-8") as f:
                cache_data = json.load(f)

        cache_key = f"{payload.sub_category.strip().lower()}_{payload.user_country.strip().lower()}"

        # --------------------------------------------------
        # 3. Cache Hit
        # --------------------------------------------------
        if cache_key in cache_data:

            cached_rules = cache_data[cache_key]

            # SAFE parsing
            if isinstance(cached_rules, list):
                rules_dict = {str(i+1): r for i, r in enumerate(cached_rules)}

            elif isinstance(cached_rules, dict):

                if "rules" in cached_rules and isinstance(cached_rules["rules"], dict):
                    rules_dict = cached_rules["rules"]
                else:
                    rules_dict = cached_rules

            else:
                rules_dict = {}

            for rule_id, rule_text in rules_dict.items():

                if isinstance(rule_text, dict):
                    rule_text = rule_text.get("rule_text") or rule_text.get("rule") or str(rule_text)

                rule = db.query(ComplianceRuleStatus).filter_by(
                    email=payload.email,
                    rule_id=rule_id
                ).first()

                if not rule:
                    db.add(
                        ComplianceRuleStatus(
                            email=payload.email,
                            sub_category=payload.sub_category,
                            user_country=payload.user_country,
                            rule_id=rule_id,
                            name=user_name,
                            rule_text=rule_text,
                            completed=False
                        )
                    )

            db.commit()

            return {
                "success": True,
                "cached": True,
                "rules": {
                    "success": True,
                    "sub_category": payload.sub_category,
                    "rules": rules_dict
                },
                "message": "Rules loaded from cache ✅"
            }

        # --------------------------------------------------
        # 4. CSV Lookup
        # --------------------------------------------------
        csv_path = os.path.join("data", "uploads", "stored_path.csv")

        if not os.path.exists(csv_path):
            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "message": f"CSV mapping file not found at {csv_path}"
                }
            )

        df = pd.read_csv(csv_path)

        matched_row = df[
            (df["sub_category"].str.strip().str.lower() == payload.sub_category.strip().lower()) &
            (df["country"].str.strip().str.lower() == payload.user_country.strip().lower())
        ]

        if matched_row.empty:
            return JSONResponse(
                status_code=404,
                content={
                    "success": False,
                    "message": "No PDF found for this sub_category + country"
                }
            )

        pdf_url = matched_row.iloc[0]["Azure_SAS_URL"]

        # --------------------------------------------------
        # 5. Download PDF
        # --------------------------------------------------
        azure_response = requests.get(pdf_url, timeout=30)
        azure_response.raise_for_status()

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(azure_response.content)
            temp_pdf_path = tmp.name

        # --------------------------------------------------
        # 6. Gemini Extraction
        # --------------------------------------------------
        try:

            uploaded_file = client.files.upload(file=temp_pdf_path)

            prompt = """
You are a regulatory compliance analyst.

Extract all compliance rules from the document.

Return JSON only.

Format:
{
  "rules": {
    "RULE-ID": "rule text"
  }
}
"""

            gemini_response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[uploaded_file, prompt]
            )

        finally:
            if os.path.exists(temp_pdf_path):
                os.remove(temp_pdf_path)

        # --------------------------------------------------
        # 7. Parse Gemini Response
        # --------------------------------------------------
        text = gemini_response.text.strip()
        text = text.replace("```json", "").replace("```", "").strip()

        rules_data = json.loads(text)

        if isinstance(rules_data, list):
            rules_dict = {str(i+1): r for i, r in enumerate(rules_data)}

        elif isinstance(rules_data, dict):

            if "rules" in rules_data and isinstance(rules_data["rules"], dict):
                rules_dict = rules_data["rules"]
            else:
                rules_dict = rules_data

        else:
            rules_dict = {}

        # --------------------------------------------------
        # 8. Save Cache
        # --------------------------------------------------
        cache_data[cache_key] = {
            "success": True,
            "sub_category": payload.sub_category,
            "rules": rules_dict
        }

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, indent=4, ensure_ascii=False)

        # --------------------------------------------------
        # 9. Save DB
        # --------------------------------------------------
        inserted_count = 0

        for rule_id, rule_text in rules_dict.items():

            if isinstance(rule_text, dict):
                rule_text = rule_text.get("rule_text") or rule_text.get("rule") or str(rule_text)

            rule = db.query(ComplianceRuleStatus).filter_by(
                email=payload.email,
                rule_id=rule_id
            ).first()

            if not rule:

                db.add(
                    ComplianceRuleStatus(
                        email=payload.email,
                        sub_category=payload.sub_category,
                        user_country=payload.user_country,
                        rule_id=rule_id,
                        name=user_name,
                        rule_text=rule_text,
                        completed=False
                    )
                )

                inserted_count += 1

        db.commit()

        # --------------------------------------------------
        # 10. Return Response
        # --------------------------------------------------
        return {
            "success": True,
            "cached": False,
            "inserted_rules": inserted_count,
            "rules": {
                "success": True,
                "sub_category": payload.sub_category,
                "rules": rules_dict
            },
            "message": "Rules extracted + stored successfully ✅"
        }

    except Exception as e:

        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": str(e)
            }
        )
    
@router.get("/resources/", tags=["Business User"])
def resource_list():
    try:
        csv_file = os.path.join(MEDIA_ROOT, "uploads/stored_paths_logs.csv")
        resources = []
        if os.path.exists(csv_file):
            with open(csv_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if not row["ID"].strip(): continue
                    created_on = datetime.strptime(row["Timestamp"], "%Y-%m-%d %H:%M:%S").isoformat() + "Z" if row["Timestamp"] else None
                    resources.append({"id": int(row["ID"]), "resource_name": row["sub_category"], "sub_category_country": row["country"], "resource_url": row["Azure_SAS_URL"], "created_on": created_on})
        return {"status": "success", "data": resources}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})

@router.post("/compliance/", tags=["Business User"])
def store_compliance_json(payload: ComplianceStoreRequest, db: Session = Depends(get_db)):
    try:
        # Check if rules exist
        all_rules = db.query(ComplianceRuleStatus).filter_by(
            email=payload.email,
            sub_category=payload.sub_category,
            user_country=payload.user_country
        )

        if not all_rules.first():
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": "No compliance rules found. Run display_rules first."
                }
            )

        # ----------------------------
        # Update Completed Rules
        # ----------------------------
        db.query(ComplianceRuleStatus).filter(
            ComplianceRuleStatus.email == payload.email,
            ComplianceRuleStatus.sub_category == payload.sub_category,
            ComplianceRuleStatus.user_country == payload.user_country,
            ComplianceRuleStatus.rule_id.in_(payload.compliance_completed)
        ).update(
            {"completed": True},
            synchronize_session=False
        )

        # ----------------------------
        # Update Pending Rules
        # ----------------------------
        db.query(ComplianceRuleStatus).filter(
            ComplianceRuleStatus.email == payload.email,
            ComplianceRuleStatus.sub_category == payload.sub_category,
            ComplianceRuleStatus.user_country == payload.user_country
        ).filter(
            ~ComplianceRuleStatus.rule_id.in_(payload.compliance_completed)
        ).update(
            {"completed": False},
            synchronize_session=False
        )

        db.commit()

        # ----------------------------
        # Get Pending Rules
        # ----------------------------
        pending_rules = db.query(ComplianceRuleStatus).filter_by(
            email=payload.email,
            sub_category=payload.sub_category,
            user_country=payload.user_country,
            completed=False
        ).all()

        pending_list = [
            {"rule_id": r.rule_id, "rule_text": r.rule_text}
            for r in pending_rules
        ]

        # ----------------------------
        # Send Email Reminder
        # ----------------------------
        if pending_rules and YAGMAIL_USER and YAGMAIL_PASS:
            pending_text = "\n\n".join(
                [f"{r.rule_id}: {r.rule_text}" for r in pending_rules]
            )

            yag = yagmail.SMTP(YAGMAIL_USER, YAGMAIL_PASS)

            yag.send(
                to=payload.email,
                subject="Pending Compliance Rules Reminder",
                contents=f"""
Hello,

You still have pending compliance rules:

{pending_text}

Please login and complete them.
"""
            )

        # ----------------------------
        # Backup JSON
        # ----------------------------
        output_dir = os.path.join(MEDIA_ROOT, "compliance")
        os.makedirs(output_dir, exist_ok=True)

        json_file_path = os.path.join(output_dir, "compliance_data.json")

        if os.path.exists(json_file_path):
            with open(json_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = []

        data.append({
            "id": len(data) + 1,
            "email": payload.email,
            "sub_category": payload.sub_category,
            "user_country": payload.user_country,
            "completed_rules": payload.compliance_completed,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

        with open(json_file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

        # ----------------------------
        # Final Response
        # ----------------------------
        return {
            "success": True,
            "message": "Compliance status updated successfully",
            "pending_rules": pending_list
        }

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": str(e)
            }
        )

# ==========================================
# STATISTICS & COMPARISONS
# ==========================================

@router.get("/statistics/", tags=["Business User"])
def statistics_view(subcategory: str = Query(...), db: Session = Depends(get_db)):
    # Overall Stats
    total_users = db.query(User).count()
    selected_users = db.query(User).filter(User.sub_category == subcategory).count()
    other_users = total_users - selected_users
    other_percentage = round((other_users / total_users) * 100, 2) if total_users > 0 else 0

    # Monthly Stats Calculation
    monthly_total = db.query(
        func.date_trunc('month', User.created_at).label('month'), 
        func.count(User.id).label('total')
    ).group_by(func.date_trunc('month', User.created_at)).order_by('month').all()
    
    selected_monthly = db.query(
        func.date_trunc('month', User.created_at).label('month'), 
        func.count(User.id).label('selected')
    ).filter(User.sub_category == subcategory).group_by(func.date_trunc('month', User.created_at)).all()
    
    selected_map = {item.month: item.selected for item in selected_monthly}
    monthly_counts = []
    
    for item in monthly_total:
        month_str = item.month.strftime("%b")
        total = item.total
        selected = selected_map.get(item.month, 0)
        
        # Calculate percentage for this specific month
        other_percentage_month = round((selected / total) * 100, 2) if total > 0 else 0
        
        monthly_counts.append({
            "month": month_str, 
            "count": other_percentage_month
        })

    return {
        "subcategory": subcategory, 
        "selected_users": selected_users, 
        "other_users": other_users, 
        "other_percentage": other_percentage, 
        "monthly_counts": monthly_counts
    }

def extract_country_section(country_name, file_path):
    COUNTRY_MAP = {"India": "## Regulatory Comparison with India", "United States": "## Regulatory Comparison with United States", "USA": "## Regulatory Comparison with United States", "United Kingdom": "## Regulatory Comparison with United Kingdom", "UK": "## Regulatory Comparison with United Kingdom", "Australia": "## Regulatory Comparison with Australia", "Singapore": "## Regulatory Comparison with Singapore", "SG": "## Regulatory Comparison with Singapore"}
    if not os.path.exists(file_path): return None
    with open(file_path, "r", encoding="utf-8") as f: content = f.read()
    heading = COUNTRY_MAP.get(country_name)
    if not heading: return None
    pattern = rf"^{re.escape(heading)}\s*(.*?)(?=^## Regulatory Comparison with|\Z)"
    match = re.search(pattern, content, re.DOTALL | re.MULTILINE)
    return heading + "\n\n" + match.group(1).strip() if match else None

@router.post("/compliance-compare/", tags=["Business User"])
def compliance_compare(payload: ComplianceCompareRequest):
    CATEGORY_MAP = {"Banking and Fintech": "BankingAndFintech.md", "Payment service providers": "PaymentServiceProviders.md", "Lending platforms": "LendingPlatforms.md", "Investment and wealth management platforms": "InvestmentWealth.md", "Insurtech": "Insurtech.md", "Regtech": "Regtech.md", "Cryptocurrency and Blockchain related Services": "CryptoBlockchain.md", "Ancillary Service Providers": "AncillaryServices.md", "Financial Advisory Services": "FinancialAdvisory.md", "Fund Management & Custodian": "FundManagement.md", "Shariat": "Shariat.md"}
    selected = [c for c in [payload.country1, payload.country2, payload.country3] if c]
    md_file = CATEGORY_MAP.get(payload.category)
    
    if not md_file:
        return JSONResponse(status_code=400, content={"error": "Invalid category selected"})

    file_path = os.path.join(os.path.dirname(__file__), "compliance_data", md_file)
    result = {country: extract_country_section(country, file_path) or "No compliance data found" for country in selected}
    
    return {"selected_category": payload.category, "selected_countries": selected, "comparison_result": result}

@router.get("/get-countries/", tags=["Business User"])
def get_compare_countries():
    COUNTRY_MAP = {"India": "", "US": "", "UAE": "", "China": "" }
    return {"countries": list(COUNTRY_MAP.keys())}

async def get_language_data():
    """Load language codes from CSV"""
    df = pd.read_csv("language_code.csv")
    return df

async def translate_response(text, lang_code):
    """Translate text to target language"""
    if lang_code == "en":
        return text
    try:
        translator = GoogleTranslator(source="en", target=lang_code)
        return translator.translate(text)
    except Exception as e:
        print(f"Translation error: {e}")
        return text
    


@router.post("/compliance_bot/", tags=["Compliance Bot"])
def compliance_bot(request: Request, payload: ComplianceBotRequest, db: Session = Depends(get_db)):

    try:
        ques_prompt = payload.question

        # ==============================
        # Get email from session
        # ==============================
        user_email = request.session.get("user_email")

        if not user_email:
            return JSONResponse(
                status_code=401,
                content={"error": "User not logged in"}
            )

        # ==============================
        # Load user settings
        # ==============================
        user_settings = db.query(UserSettings).filter_by(email=user_email).first()

        language = user_settings.language if user_settings and user_settings.language else "English"
        country = user_settings.country if user_settings and user_settings.country else "India"

        # ==============================
        # All sectors
        # ==============================
        sector_text = ", ".join(ALL_SECTORS)

        # ==============================
        # RAG AI Answer
        # ==============================
        rag_answer = generate_ai_response(
            question=ques_prompt,
            country=country,
            sector=sector_text,
            language=language
        )

        # ==============================
        # SQL Prompt
        # ==============================
        q_prompt = f"""
Generate ONLY a valid PostgreSQL SQL query in a single line for the following user request:

User Request:
{ques_prompt}

Database Engine: PostgreSQL
Table Name: "compliance_rule_status"

Columns:
id, name, email, sub_category, user_country, rule_id, rule_text, completed, last_updated

Column Meanings:
- rule_text = compliance description
- sub_category = industry/category
- user_country = applicable country
- completed = BOOLEAN (TRUE = completed, FALSE = incomplete)

Rules:
- Use PostgreSQL syntax
- Use STRING_AGG instead of GROUP_CONCAT
- Return ONLY SQL in one line
"""

        # ==============================
        # LLM Generate SQL
        # ==============================
        model = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=GOOGLE_API_KEY,
            temperature=0.2,
        )

        res = model.invoke(q_prompt)

        raw_query = res.content.replace("```sql", "").replace("```", "").strip()

        print("Generated SQL:", raw_query)

        # ==============================
        # SQL Security Check
        # ==============================
        if not raw_query.lower().startswith("select"):
            raise Exception("Unsafe query blocked. Only SELECT queries are allowed.")

        # ==============================
        # Execute SQL
        # ==============================
        result = db.execute(text(raw_query))

        columns = result.keys()

        raw_rows = [dict(zip(columns, row)) for row in result.fetchall()]

        # ==============================
        # Explanation Prompt
        # ==============================
        explain_prompt = f"""
User Question:
{ques_prompt}

SQL Result:
{raw_rows}

Important:
- completion_percentage is already a percentage (0-100).
- Do not multiply or rescale.

Explain the result clearly in {language}.
Do not show SQL.
"""

        explain_res = model.invoke(explain_prompt)

        # ==============================
        # Final Response
        # ==============================
        return {
            "source": "ai",
            "rag_answer": rag_answer,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )