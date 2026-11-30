
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import jwt
from jwt.exceptions import InvalidTokenError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from slowapi import Limiter
from slowapi.util import get_remote_address
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from passwordgen import PasswordGenerator


# ------------------------------- Rate Limiter & JWT Config --------------------------------
limiter = Limiter(key_func=get_remote_address)

class Settings (BaseSettings):
    model_config = SettingsConfigDict (env_file = "key.env")

    SECRET_KEY                  : str
    ALGORITHM                   : str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES : int = 30

settings = Settings()

credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Couldn't validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def create_access_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm = settings.ALGORITHM)


# ------------------------------- User Models & In-Memory DB --------------------------------
class UserOut(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    username: str = Field(..., min_length=3, max_length=50)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if len(cleaned) < 3:
            raise ValueError("Username must be at least 3 characters long.")
        if not cleaned.isalnum():
            raise ValueError("Username must be alphanumeric.")
        return cleaned


class UserIn(UserOut):
    password: str = Field(..., min_length=8, max_length=64)

    @model_validator(mode="after")
    def pass_not_name(self):
        if self.username in self.password.lower():
            raise ValueError("Password can't contain username.")
        return self


class UserInDB(UserOut):
    hashed_password: str


user_db: dict[str, UserInDB] = {}

# ------------------------------- Authentication Router --------------------------------
router = APIRouter(tags=["Auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


# ------------------------------- Password Hashing & Verification --------------------------------
def hash_password(plain_password: str) -> str:
    salt = secrets.token_hex(8)
    hashed = hashlib.sha256((salt + plain_password).encode()).hexdigest()
    return f"{salt}${hashed}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        salt, hashed = stored_hash.split("$")
    except ValueError:
        return False
    check_hash = hashlib.sha256((salt + plain_password).encode()).hexdigest()
    return secrets.compare_digest(check_hash, hashed)


# ------------------------------- Auth Endpoints --------------------------------
@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def signup(request: Request, new_user: UserIn):
    if new_user.username in user_db:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username not available",
        )

    user_record = UserInDB(
        username=new_user.username,
        hashed_password=hash_password(new_user.password),
    )
    user_db[new_user.username] = user_record
    return user_record


@router.post("/login")
@limiter.limit("5/minute")
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
    username = form_data.username.strip().lower()
    user_record = user_db.get(username)
    if not user_record or not verify_password(form_data.password, user_record.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid details provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(user_record.username)
    return {"access_token": token, "token_type": "bearer"}


def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInDB:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
    except InvalidTokenError:
        raise credentials_exception

    user = user_db.get(username)
    if user is None:
        raise credentials_exception
    return user


@router.get("/me", response_model=UserOut)
def read_me(current_user: UserInDB = Depends(get_current_user)):
    return current_user


@router.get("/password-generator")
@limiter.limit("10/minute")
def gen_password(
    request: Request,
    length: int = Query(default=12, ge=8, le=64),
    upcase: bool = True,
    lowcase: bool = True,
    digits: bool = True,
    symbol: bool = True,
):
    try:
        generator = PasswordGenerator(
            length=length,
            upcase=upcase,
            lowcase=lowcase,
            digits=digits,
            symbol=symbol,
        )
        return {"generated_password": generator.generate()}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
