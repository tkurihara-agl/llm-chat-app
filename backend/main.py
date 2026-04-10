from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

from database import init_db
from schemas import (
    SessionCreate, SessionResponse,
    ChatRequest, ChatResponse,
    MessageResponse, MemoryResponse, FileUploadResponse
)
import agent as agent_module
import memory as memory_module
import file_handler

app = FastAPI(
    title="LLM Chat API",
    description="Streamlit UIと連携するチャットバックエンド",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 開発時は全許可。本番では特定のオリジンに絞る
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    init_db()

@app.get("/")
def root():
    return {"status": "ok", "messages": "LLM Chat API is running"}

@app.post("/sessions", response_model=SessionResponse)
def create_session(body: SessionCreate):
    """新しいセッションを作成する"""
    session_id = agent_module.create_session(title=body.title, model=body.model)
    session = agent_module.get_session(session_id)
    return SessionResponse(**session)

@app.get("/sessions", response_model=list[SessionResponse])
def list_sessions():
    """全セッションを更新日時の降順で返す"""
    sessions = agent_module.get_sessions()
    return [SessionResponse(**s) for s in sessions]

@app.get("/sessions/{session_id}", response_model=SessionResponse)
def get_session(session_id: str):
    """指定IDのセッションを返す"""
    session = agent_module.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    return SessionResponse(**session)

@app.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    """セッションを削除する（会話履歴も削除）"""
    session = agent_module.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    agent_module.delete_session(session_id)
    return {"message": "セッションを削除しました"}

@app.post("/sessions/{session_id}/chat", response_model=ChatResponse)
def chat(session_id: str, body: ChatRequest):
    session = agent_module.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    
    model = body.model or session["model"]

    try:
        result = agent_module.chat(
            session_id=session_id,
            user_message=body.message,
            model=model,
            use_search=body.use_search,
            use_thinking=body.use_thinking,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"チャット処理エラー: {str(e)}")
    
    return ChatResponse(
        response=result["response"],
        thinking=result["thinking"],
        search_result=result["search_result"],
        tools_used=result["tools_used"],
        session_id=session_id,
    )

@app.post("/sessions/{session_id}/upload", response_model=FileUploadResponse)
async def upload_file(
    session_id: str,
    message: str = Form(default="このファイルについて教えてください"),
    use_search: bool = Form(default=False),
    model: Optional[str] = Form(default=None),
    file: UploadFile = File(...)
):
    session =agent_module.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    
    content = await file.read()
    filename = file.filename

    file_data = file_handler.process_file(filename, content)

    file_id = file_handler.save_uploaded_file(
        session_id=session_id,
        filename=filename,
        content=content,
        file_data=file_data,
    )

    used_model = model or session["model"]

    try:
        result = agent_module.chat(
            session_id=session_id,
            user_message=message,
            model=used_model,
            use_search=use_search,
            file_data=file_data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ファイル処理エラー:{str(e)}")

    return FileUploadResponse(
        file_id=file_id,
        filename=filename,
        filetype=file_data["filetype"],
        message=result["response"],
    )


@app.get("/sessions/{session_id}/messages", response_model=list[MessageResponse])
def get_messages(session_id: str):
    from database import get_connection

    session = agent_module.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, role, content, has_file, created_at
        FROM conversations
        WHERE session_id = ?
        ORDER BY id ASC
    """, (session_id,))
    rows = cursor.fetchall()
    conn.close()

    return [
        MessageResponse(
            id=row["id"],
            role=row["role"],
            content=row["content"],
            has_file=bool(row["has_file"]),
            created_at=row["created_at"],
        )
        for row in rows
    ]

@app.get("/memories", response_model=list[MemoryResponse])
def get_memories():
    memories = memory_module.get_all_memories()
    return [MemoryResponse(**m) for m in memories]

@app.delete("/memories/{memory_id}")
def delete_memory(memory_id: int):
    memory_module.delete_memory(memory_id)
    return {"message": "記憶を削除しました"}