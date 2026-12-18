from pydantic import BaseModel, Field


class UserRegistration(BaseModel):
    operator_name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)
    operator_key: str = Field(min_length=8, max_length=256)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    operator_key: str = Field(min_length=8, max_length=256)


class RegisteredUser(BaseModel):
    user_id: int
    operator_name: str
    operator_role: str
    email: str
    system_id: int


class MemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)
    role: str = Field(default="Operator", min_length=1, max_length=50)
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
