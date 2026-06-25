from sqlalchemy.orm import Session
from passlib.context import CryptContext
from .models import User, RegulatoryUser
from .schemas import RegisterRequest

# Set up the password hashing context to match your router.py
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    # bcrypt limit fix (72 bytes max)
    password_bytes = password.encode("utf-8")
    safe_password = password_bytes[:72].decode("utf-8", errors="ignore")
    return pwd_context.hash(safe_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    password_bytes = plain_password.encode("utf-8")
    safe_password = password_bytes[:72].decode("utf-8", errors="ignore")
    return pwd_context.verify(safe_password, hashed_password)

def register_user(db: Session, data: RegisterRequest):
    """
    Registers a new user in either the User or RegulatoryUser table based on user_type.
    """
    # 1. Check if email already exists in EITHER table
    existing_business = db.query(User).filter(User.email == data.email).first()
    existing_regulator = db.query(RegulatoryUser).filter(RegulatoryUser.email == data.email).first()
    
    if existing_business or existing_regulator:
        return None  # Email already registered

    # 2. Hash password
    hashed_pw = get_password_hash(data.password)

    # 3. Create the correct user type based on schema
    if data.user_type == "business":
        new_user = User(
            name=data.name,
            email=data.email,
            password=hashed_pw,
            user_type=data.user_type,
            user_country=data.user_country,
            sub_category=data.sub_category,
            country_code=data.country_code,
            phone_number=data.phone_number
        )
    else:
        new_user = RegulatoryUser(
            name=data.name,
            email=data.email,
            password=hashed_pw,
            user_type=data.user_type,
            user_country=data.user_country,
            sub_category=data.sub_category,
            country_code=data.country_code,
            phone_number=data.phone_number
        )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return new_user


def login_user(db: Session, email: str, password: str):
    """
    Checks credentials across both tables and returns the user and their type.
    """
    # Check Business User Table First
    user = db.query(User).filter(User.email == email).first()
    user_type = "business"
    
    # If not found, check Regulatory User Table
    if not user:
        user = db.query(RegulatoryUser).filter(RegulatoryUser.email == email).first()
        user_type = "regulator"

    # Verify existence and password
    if not user or not verify_password(password, user.password):
        return None, None

    return user, user_type