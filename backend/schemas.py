from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from config import DEFAULT_MODEL, DEFAULT_SESSION_TITLE

# セッション
class SessionCreate(BaseModel):
    title: str = DEFAULT_SESSION_TITLE
    model: str = DEFAULT_MODEL

class SessionResponse(BaseModel):
    id: str
    title: str
    model: str
    created_at: str
    updated_at: str

# チャット
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    use_search: bool = False
    model: Optional[str] = None
    use_thinking: bool = False

class ChatResponse(BaseModel):
    response: str
    thinking: str = ""
    search_result: str = ""
    tools_used: list[str] = []
    session_id: str

# メッセージ履歴
class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    has_file: bool
    created_at: str

# 長期記憶
class MemoryResponse(BaseModel):
    id: int
    content: str
    category: str
    importance: int
    created_at: str
    access_count: int

# ファイルアップロード
class FileUploadResponse(BaseModel):
    file_id: int
    filename: str
    filetype: str
    message: str