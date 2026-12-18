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
