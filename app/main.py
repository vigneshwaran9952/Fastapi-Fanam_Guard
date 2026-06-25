import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv

from core.database import engine, create_tables
from business import models
from business.router import initialize_rag
from business.router import router as business_router
from guest.router import router as guest_router


# ==========================================
# Load Environment Variables
# ==========================================
load_dotenv()


# ==========================================
# Create FastAPI App
# ==========================================
app = FastAPI(
    title="Fanam Guard API",
    description="FastAPI migration of the Fanam Guard Backend",
    version="1.0.0"
)


# ==========================================
# Startup Events
# ==========================================
@app.on_event("startup")
def startup_event():
    print("🚀 Starting Fanam Guard API...")

    # Create database tables
    create_tables()

    # Initialize RAG system
    print("🚀 Initializing RAG system...")
    initialize_rag()


# ==========================================
# Session Middleware
# ==========================================
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-in-production")

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    max_age=14 * 24 * 60 * 60,
    same_site="lax",
    https_only=False
)


# ==========================================
# CORS Middleware
# ==========================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# Media Directory
# ==========================================
os.makedirs("media", exist_ok=True)
app.mount("/media", StaticFiles(directory="media"), name="media")


# ==========================================
# Routers
# ==========================================
app.include_router(
    business_router,
    prefix="/business/api",
    tags=["Business User"]
)

app.include_router(
    guest_router,
    prefix="/guest"
)


# ==========================================
# Root Endpoint
# ==========================================
@app.get("/")
def read_root():
    return {"message": "Welcome to the Fanam Guard API 🚀"}