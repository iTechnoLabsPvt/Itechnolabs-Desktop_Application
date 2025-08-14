import random
from fastapi import APIRouter, HTTPException, Depends 
from sqlalchemy.orm import Session 
from pydantic import BaseModel, EmailStr , constr
from database import database
from models.models import User
from utils import jwt_handler,emails_utils
from passlib.context import CryptContext
from datetime import datetime, timedelta
from utils.emails_utils import send_email_template
import asyncio
import os
from dotenv import load_dotenv
from fastapi import Response
from fastapi.responses import JSONResponse
load_dotenv()

import random
from datetime import datetime, timedelta
router = APIRouter()

class UserRegister(BaseModel):
    name: str
    email: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str
def generate_otp():
    return str(random.randint(100000, 999999))



from jose import jwt
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")



@router.post("/register")
async def register(user: UserRegister, db: Session = Depends(database.get_db)):
    existing_user = db.query(User).filter(User.email == user.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    hashed_password = pwd_context.hash(user.password)
    # Generate OTP
    otp = generate_otp()
    expiry = datetime.utcnow() + timedelta(minutes=30)

    new_user = User(name=user.name, email=user.email, password=hashed_password,verification_otp=otp,otp_expiry=expiry)  # 🔒 Hash in production!
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    # Send email with OTP
    await send_email_template(
        to_email=new_user.email,
        subject="Verify Your Email",
        template_name="verify_email.html",
        context={"name": new_user.name, "otp": otp}
    )

    return {"message": "User registered. Please verify your email using the OTP sent."}

class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    remember_me: bool = False

@router.post("/login")
def login(
    login_req: LoginRequest,
    response: Response,
    db: Session = Depends(database.get_db),
):
    db_user = db.query(User).filter(User.email == login_req.email).first()
    
    if not db_user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not db_user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified. Please check your inbox.")

    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    if not pwd_context.verify(login_req.password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    user_data = {"id": db_user.id, "email": db_user.email}
    access_token = jwt_handler.create_access_token(user_data)
    refresh_token = jwt_handler.create_refresh_token(user_data)

    payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
    expiry = payload.get("exp")

    # Set cookie max_age based on remember_me
    if login_req.remember_me:
        access_max_age = 7 * 24 * 60 * 60  # 7 days
        refresh_max_age = 30 * 24 * 60 * 60  # 30 days
    else:
        access_max_age = 2 * 60 * 60  # 2 hours
        refresh_max_age = 7 * 24 * 60 * 60  # 7 days

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=True,
        samesite="None",
        max_age=access_max_age,
        path="/"
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,  
        samesite="None", 
        max_age=refresh_max_age,
        path="/"
    )

    return {
        "message": "Login successful",
        "token_expiry": expiry,
        "user": user_data
    }

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    return {"message": "Logged out successfully"}

class VerifyEmailRequest(BaseModel):
    email: EmailStr
    otp: constr(min_length=4, max_length=8)

@router.post("/verify-email")
def verify_email(data: VerifyEmailRequest, db: Session = Depends(database.get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.verification_otp != data.otp or datetime.utcnow() > user.otp_expiry:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    user.is_verified = True
    user.verification_otp = None
    user.otp_expiry = None
    db.commit()

    return {"message": "✅ Email verified successfully"}

class ResendVerificationRequest(BaseModel):
    email: EmailStr

@router.post("/resend-verification-otp")
async def resend_verification_otp(data: ResendVerificationRequest, db: Session = Depends(database.get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.is_verified:
        raise HTTPException(status_code=400, detail="Email is already verified")

    otp = generate_otp()
    expiry = datetime.utcnow() + timedelta(minutes=30)

    user.verification_otp = otp
    user.otp_expiry = expiry
    db.commit()

    await send_email_template(
        to_email=user.email,
        subject="Resend: Verify Your Email",
        template_name="verify_email.html",
        context={"name": user.name, "otp": otp}
    )

    return {"message": "Verification OTP resent to your email"}

class OTPVerifyRequest(BaseModel):
    email: EmailStr
    otp: str
    new_password: str



def store_otp_for_user(user_id: int, otp: str, expires_at: datetime, db: Session):
    user = db.query(User).filter(user_id == User.id).first()
    if user:
        user.reset_otp = otp
        user.otp_expiry = expires_at
        db.commit()
# Save this to DB (OTP + expiry)
def generate_otp():
    return str(random.randint(1000, 9999))
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


@router.post("/verify-reset-otp")
def verify_email(data: VerifyEmailRequest, db: Session = Depends(database.get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.reset_otp != data.otp or datetime.utcnow() > user.otp_expiry:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")


    return {"message": "✅ Email verified successfully"}

class ResendResetOtpRequest(BaseModel):
    email: EmailStr

@router.post("/resend-reset-otp")
async def resend_reset_otp(data: ResendResetOtpRequest, db: Session = Depends(database.get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    otp = generate_otp()
    expiry = datetime.utcnow() + timedelta(minutes=10)

    user.reset_otp = otp
    user.otp_expiry = expiry
    db.commit()

    await send_email_template(
        to_email=user.email,
        subject="Resend: Your Password Reset Code",
        template_name="reset_password.html",
        context={"name": user.name, "otp": otp}
    )

    return {"message": "Reset OTP resent to your email"}


@router.post("/forgot_password")
async def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(database.get_db)):
    user = db.query(User).filter(data.email == User.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    otp = generate_otp()
    expiry = datetime.utcnow() + timedelta(minutes=10)

    # Store OTP (you can customize this function and model)
    store_otp_for_user(user.id, otp, expiry, db)

    await send_email_template(
        to_email=user.email,
        subject="Your Password Reset Code",
        template_name="reset_password.html",
        context={"name": user.name, "otp": otp}
    )
    return {"message": "Sent the email with token"}


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: constr(min_length=4, max_length=8)
    new_password: constr(min_length=6)
    confirm_password: constr(min_length=6)

# 🚀 FastAPI Endpoint
@router.post("/reset-password")
def reset_password_with_otp(data: ResetPasswordRequest, db: Session = Depends(database.get_db)):
    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    user = db.query(User).filter(data.email == User.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.reset_otp != data.otp or datetime.utcnow() > user.otp_expiry:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    hashed_password = pwd_context.hash(data.new_password)
    user.password = hashed_password
    user.reset_otp = None
    user.otp_expiry = None
    db.commit()

    return {"message": "Password has been successfully reset."}


'''from starlette.config import Config
from authlib.integrations.starlette_client import OAuth
import os
from fastapi import  Request
from fastapi.responses import  JSONResponse

# OAuth config
config = Config(environ=os.environ)
oauth = OAuth(config)

# Register Google
oauth.register(
    name='google',
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    access_token_url='https://oauth2.googleapis.com/token',
    authorize_url='https://accounts.google.com/o/oauth2/v2/auth',
    userinfo_endpoint='https://openidconnect.googleapis.com/v1/userinfo',
    client_kwargs={'scope': 'openid email profile'},
)

# Register Microsoft
oauth.register(
    name='microsoft',
    client_id=os.getenv("MICROSOFT_CLIENT_ID"),
    client_secret=os.getenv("MICROSOFT_CLIENT_SECRET"),
    access_token_url='https://login.microsoftonline.com/common/oauth2/v2.0/token',
    authorize_url='https://login.microsoftonline.com/common/oauth2/v2.0/authorize',
    userinfo_endpoint='https://graph.microsoft.com/v1.0/me',
    client_kwargs={'scope': 'User.Read openid email profile'},
)

@router.get("/auth/login/{provider}")
async def login(provider: str, request: Request):
    redirect_uri = request.url_for('auth_callback', provider=provider)
    return await oauth.create_client(provider).authorize_redirect(request, redirect_uri)

@router.get("/auth/callback/{provider}")
async def auth_callback(provider: str, request: Request):
    token = await oauth.create_client(provider).authorize_access_token(request)
    user = await oauth.create_client(provider).parse_id_token(request, token) \
           if provider == 'google' else \
           await oauth.create_client(provider).get('me', token=token)
    
    user_info = user if provider == 'google' else user.json()
    
    return JSONResponse({
        "provider": provider,
        "user": user_info
    })'''