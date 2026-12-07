from pydantic import BaseModel


class ReadTokenDto(BaseModel):
    access_token: str
    token_type: str = "bearer"
