from pydantic import BaseModel, Field


class SystemCreate(BaseModel):
    user_id: int = Field(gt=0)
    hostname: str = Field(min_length=1, max_length=255)
    ip_address: str | None = Field(default=None, max_length=45)
    os_name: str | None = Field(default=None, max_length=100)
    os_version: str | None = Field(default=None, max_length=100)
    architecture: str | None = Field(default=None, max_length=50)
    environment: str | None = Field(default=None, max_length=50)
    status: str = Field(default="active", max_length=30)


class SystemUpdate(BaseModel):
    hostname: str = Field(min_length=1, max_length=255)
    ip_address: str | None = Field(default=None, max_length=45)
    os_name: str | None = Field(default=None, max_length=100)
    os_version: str | None = Field(default=None, max_length=100)
    architecture: str | None = Field(default=None, max_length=50)
    environment: str | None = Field(default=None, max_length=50)
    status: str = Field(default="active", max_length=30)


class SystemResponse(BaseModel):
    id: int
    user_id: int
    hostname: str
    ip_address: str | None
    os_name: str | None
    os_version: str | None
    architecture: str | None
    environment: str | None
    status: str | None

    class Config:
        from_attributes = True
