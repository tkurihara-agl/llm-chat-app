# FastAPI 開発ガイド

## FastAPIとは

FastAPIはPython製の高速なWebAPIフレームワークです。
型ヒントを使うことで自動的にバリデーションとドキュメント生成が行われます。

## インストール

```bash
pip install fastapi uvicorn
```

## 基本的な使い方

```python
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Item(BaseModel):
    name: str
    price: float

@app.get("/items/{item_id}")
def get_item(item_id: int):
    return {"id": item_id}

@app.post("/items")
def create_item(item: Item):
    return item
```

## 起動方法

```bash
uvicorn main:app --reload
```

## Pydanticによるバリデーション

Pydanticモデルを使うとリクエストの型チェックが自動で行われます。

```python
from pydantic import BaseModel, Field
from typing import Optional

class CreateUser(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    email: str
    age: Optional[int] = None
```

## エラーハンドリング

```python
from fastapi import HTTPException

@app.get("/users/{user_id}")
def get_user(user_id: int):
    user = db.find(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="ユーザーが見つかりません")
    return user
```

## 依存性注入（Depends）

共通処理を再利用するための仕組みです。

```python
from fastapi import Depends

def get_current_user(token: str):
    # トークンを検証してユーザーを返す
    return verify_token(token)

@app.get("/profile")
def get_profile(user = Depends(get_current_user)):
    return user
```

## ミドルウェア（CORS）

フロントエンドからAPIを呼ぶ場合はCORSの設定が必要です。

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## ファイルアップロード

```python
from fastapi import UploadFile, File

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    content = await file.read()
    return {"filename": file.filename, "size": len(content)}
```
