from uuid import UUID

from pydantic import BaseModel, Field

from backend.app.auth.security import AuthChannel


class TelegramLogin(BaseModel):
    init_data: str = Field(min_length=1, max_length=16384)


class DevLogin(BaseModel):
    device_id: UUID


class UserView(BaseModel):
    id: UUID
    name: str
    channel: AuthChannel = "telegram"


class Session(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserView
