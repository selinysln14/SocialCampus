from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, ConfigDict
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator

class RegisterRequest(BaseModel): #Kayıt olurken ne lazım
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email_domain(cls, email: str) -> str:
        if not email.lower().endswith("@std.yeditepe.edu.tr"):
            raise ValueError("Only Yeditepe University student email addresses (@std.yeditepe.edu.tr) are allowed.")
        return email.lower()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel): #Kullanıcı bilgilerini frontend'e döndürmek için kullanılacak
    id: int
    first_name: str
    last_name: str
    email: EmailStr
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"