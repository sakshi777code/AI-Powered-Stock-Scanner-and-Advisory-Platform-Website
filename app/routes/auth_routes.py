from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.models import User
from app.auth import hash_password, verify_password, create_access_token, generate_otp
from app.email import send_otp_email
from app.database import get_db
from app.security import get_current_user

router = APIRouter()


class UserCreate(BaseModel):
    username: str
    email: str
    password: str


class UserLogin(BaseModel):
    email: str
    password: str


class VerifyOTP(BaseModel):
    email: str
    otp: str


@router.post("/register")
async def register(user: UserCreate, db: Session = Depends(get_db)):
    email = user.email.strip().lower()
    username = user.username.strip()

    if not username or not email or len(user.password) < 4:
        raise HTTPException(
            status_code=400,
            detail="Username, valid email, and password (min 4 chars) are required",
        )

    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    otp = generate_otp()
    new_user = User(
        username=username,
        email=email,
        hashed_password=hash_password(user.password),
        otp=otp,
        is_verified=False,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    await send_otp_email(email, otp)

    return {"message": "OTP sent to email", "email": email}


@router.post("/verify-otp")
def verify_otp(data: VerifyOTP, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.otp != data.otp.strip():
        raise HTTPException(status_code=400, detail="Invalid OTP")

    user.is_verified = True
    user.otp = None
    db.commit()

    return {"message": "Account verified successfully"}


@router.post("/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    email = user.email.strip().lower()
    db_user = db.query(User).filter(User.email == email).first()

    if not db_user or not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid email or password")

    if not db_user.is_verified:
        raise HTTPException(status_code=403, detail="Account not verified. Please verify your OTP.")

    token = create_access_token({"sub": db_user.email, "username": db_user.username})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "username": db_user.username,
            "email": db_user.email,
        },
    }


@router.get("/me")
def get_me(payload=Depends(get_current_user), db: Session = Depends(get_db)):
    email = payload.get("sub")
    db_user = db.query(User).filter(User.email == email).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": db_user.id,
        "username": db_user.username,
        "email": db_user.email,
        "is_verified": db_user.is_verified,
    }
