from pydantic import BaseModel, Field


class UserRegistration(BaseModel):
    operator_name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)
    operator_key: str = Field(min_length=8, max_length=256)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    operator_key: str = Field(min_length=8, max_length=256)


class UserProfileUpdate(BaseModel):
    operator_name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class PasswordResetVerify(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class PasswordResetComplete(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    reset_token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=8, max_length=256)


class RegisteredUser(BaseModel):
    user_id: int
    operator_name: str
    operator_role: str
    email: str
    access_token: str | None = None


class MemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)
    role: str = Field(default="Operator", min_length=1, max_length=50)
    access_key: str | None = Field(default=None, min_length=8, max_length=256)
    systems: list[str] = Field(default_factory=list, max_length=100)


class MemberUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)
    role: str = Field(min_length=1, max_length=50)
    access_key: str | None = Field(default=None, min_length=8, max_length=256)
    systems: list[str] = Field(default_factory=list, max_length=100)


class MemberResponse(BaseModel):
    member_id: int
    organization_id: int
    name: str
    email: str
    role: str
    access_key: str | None = None
    systems: list[str]
    email_sent: bool = False
