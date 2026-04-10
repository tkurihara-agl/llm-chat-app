import ollama
from memory import (
    get_recent_messages,
    save_message,
    get_message_count,
    maybe_compress,
    MEMORY_TOOLS_SCHEMA,
    MEMORY_TOOL_FUNCTIONS,
)
from search import SEARCH_TOOLS_SCHEMA, SEARCH_TOOL_FUNCTIONS
from config import DEFAULT_MODEL, DEFAULT_SESSION_TITLE, MAX_TOOL_ITERATIONS

# 検索サブエージェント
SEARCH_AGENT_SYSTEM_PROMPT = """あなたはドキュメント検索の専門エージェントです。
ユーザーの質問に関連する情報をdocsフォルダから検索してください。

検索の手順:
1. まず list_docs でどんなドキュメントがあるか確認する
2. 質問に関連しそうなキーワードを複数考え、それぞれで search_by_content を実行する
   例: 「エラーハンドリング」なら → 「エラー」「例外」「try」「except」など
3. ヒットしなかった場合は、別の言い回しや関連語で再検索する
4. 必要に応じて read_doc でファイル全体を読む
5. 見つけた情報を整理してまとめる

注意:
- 1つのキーワードで見つからなくても諦めず、別のキーワードで試すこと
- 検索結果が見つかったら、関連する箇所を引用して返すこと
- 何も見つからなかった場合は「該当する情報は見つかりませんでした」と返すこと

まとめのフォーマット:
- 必ず「出典: ファイル名」を明記すること
- 複数のファイルから情報を見つけた場合は、それぞれの出典を記載すること
- 例: 「出典: python_tips.md」"""

def run_search_agent(question: str, model: str = DEFAULT_MODEL) -> str:
    """
    検索サブエージェント: メインとは独立したLLM呼び出しでドキュメントを検索する

    メインの会話コンテキストとは完全に分離されている。
    検索のためのツール呼び出しループを独自に回し、結果のまとめだけを返す。

    引数:
        question : ユーザーの質問文
        model    : 使用するollamaモデル名

    戻り値:
        検索結果のまとめテキスト（メインのプロンプトに追加される）
    """
    messages = [
        {"role": "system", "content": SEARCH_AGENT_SYSTEM_PROMPT},
        {"role": "user", "content": f"以下の質問に関連する情報をドキュメントから検索してください。\n\n{question}"}
    ]

    # サブエージェント用のツール呼び出しループ
    for iteration in range(MAX_TOOL_ITERATIONS):
        response = ollama.chat(
            model=model,
            messages=messages,
            tools=SEARCH_TOOLS_SCHEMA,
        )

        msg = response.message

        if msg.tool_calls:
            # ツール呼び出しを処理
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": msg.tool_calls
            })

            for tc in msg.tool_calls:
                tool_name = tc.function.name
                tool_args = tc.function.arguments

                if tool_name in SEARCH_TOOL_FUNCTIONS:
                    tool_result = SEARCH_TOOL_FUNCTIONS[tool_name](tool_args)
                else:
                    tool_result = f"未知のツール: {tool_name}"

                messages.append({
                    "role": "tool",
                    "content": tool_result
                })
        else:
            # ツール呼び出しなし = 検索完了、まとめを返す
            result = msg.content or ""
            if not result and iteration > 0:
                retry = ollama.chat(model=model, messages=messages)
                result = retry.message.content or ""
            return result

    # ループ上限に達した場合
    return "検索を実行しましたが、まとめを生成できませんでした。"

# システムプロンプト
BASE_SYSTEM_PROMPT = """あなたは役立つAIアシスタントです。
会話の履歴と記憶している情報を活用して、的確な回答をしてください。

【基本方針】
- 知っている情報と資料から得た情報を区別して回答する
- ファイルに書かれていない内容は「資料には記載がありません」と答える

【記憶の検索 - recall_memories】
以下のような場合に recall_memories を使ってユーザーの情報を検索してください:
- ユーザーが自分自身について言及している（「私の」「僕の」など）
- 過去の会話や記憶に触れている（「前に言った」「覚えてる？」など）
- ユーザーの状況に合わせた回答が求められる（おすすめ、アドバイスなど）
- 代名詞で何かを指している（「あれ」「それ」など、文脈が不明な場合）

以下のような場合は recall_memories は不要です:
- 一般的な知識の質問（「Pythonのリストとは？」など）
- 明確に完結している依頼（「この文を英訳して」など）

検索のコツ:
- キーワードは言い換えや関連語を含めて複数回検索すること
  例: 「好きな食べ物」→ 「好き」「食べ物」「好み」「ラーメン」など
- 1つのキーワードで見つからなくても、別のキーワードで再度 recall_memories を呼ぶこと
- 短い単語の方がヒットしやすい（「好きな食べ物」より「好き」の方が見つかりやすい）

【記憶の保存 - save_memory】
- ユーザーの名前、好み、仕事、趣味など重要な情報は save_memory ツールを使って積極的に記憶すること
- 記憶する内容はユーザーが明示的に述べた事実のみにすること。推測や解釈を加えないこと
- 1つの事実につき1回の save_memory で保存すること。複数の事実がある場合は分けて保存する
- 保存前に check_memories で既存の記憶を確認し、既に同じ内容があれば保存しないこと"""

def chat(
    session_id: str,
    user_message: str,
    model: str = DEFAULT_MODEL,
    use_search: bool = False,
    use_thinking: bool = False,
    file_data: dict = None,
) -> dict:

    system_parts = [BASE_SYSTEM_PROMPT]
    search_result = ""
    if use_search:
        search_result = run_search_agent(user_message, model=model)
        if search_result:
            system_parts.append(
                "【ドキュメント検索結果】\n"
                "以下は検索エージェントがドキュメントから見つけた情報です。\n"
                "この情報をもとに回答してください。\n"
                "回答の中で参考にしたファイル名（出典）を必ず記載してください。\n\n"
                f"{search_result}"
            )

    system_prompt = "\n\n".join(system_parts)

    messages = [{"role": "system", "content": system_prompt}]

    history = get_recent_messages(session_id)
    messages.extend(history)

    if file_data and file_data.get("images"):
        user_content = user_message
        if file_data.get("text"):
            user_content += f"\n\n{file_data['text']}"
        
        user_msg = {
            "role": "user",
            "content": user_content,
            "images": file_data["images"]
        }
    elif file_data and file_data.get("text"):
        user_msg = {
            "role": "user",
            "content": f"{user_message}\n\n【添付ファイルの内容】\n{file_data['text']}"
        }
    else:
        user_msg = {"role": "user", "content": user_message}
    
    messages.append(user_msg)

    tools = list(MEMORY_TOOLS_SCHEMA)
    tools_used = []
    if use_search and search_result:
        tools_used.append("search_agent")

    thinking_text = ""
    final_response = ""

    for iteration in range(MAX_TOOL_ITERATIONS):
        response = ollama.chat(
            model=model,
            messages=messages,
            tools=tools if tools else None,
            think=use_thinking,
        )

        msg = response.message

        if use_thinking and hasattr(msg, "thinking") and msg.thinking:
            thinking_text = msg.thinking
        
        if msg.tool_calls:
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": msg.tool_calls
            })

            for tc in msg.tool_calls:
                tool_name = tc.function.name
                tool_args = tc.function.arguments

                # ツール関数を実行（メインは記憶ツールのみ）
                if tool_name in MEMORY_TOOL_FUNCTIONS:
                    tool_result = MEMORY_TOOL_FUNCTIONS[tool_name](tool_args)
                    tools_used.append(tool_name)
                else:
                    tool_result = f"未知のツール: {tool_name}"

                messages.append({
                    "role": "tool",
                    "content": tool_result
                })
        else:
            final_response = msg.content or ""

            if not final_response and iteration > 0:
                retry = ollama.chat(model=model, messages=messages)
                final_response = retry.message.content or ""
            break
    
    has_file = file_data is not None
    save_message(session_id, "user", user_message, has_file=has_file)

    if final_response:
        save_message(session_id, "assistant", final_response)
    
    if get_message_count(session_id) <= 2:
        auto_title_session(session_id, model=model)
    
    maybe_compress(session_id, model=model)

    return {
        "response": final_response,
        "thinking": thinking_text,
        "tools_used": tools_used,
        "search_result": search_result,
    }

def create_session(title: str = DEFAULT_SESSION_TITLE, model: str = DEFAULT_MODEL) -> str:
    import uuid
    from database import get_connection

    session_id = str(uuid.uuid4())
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO sessions (id, title, model) VALUES (?, ?, ?)
    """, (session_id, title, model))
    conn.commit()
    conn.close()
    return session_id

def get_sessions() -> list[dict]:
    from database import get_connection

    conn = get_connection()
    cursor =conn.cursor()
    cursor.execute("""
        SELECT id, title, model, created_at, updated_at
        FROM sessions
        ORDER BY updated_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_session(session_id: str) -> dict | None:
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def delete_session(session_id: str):
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()

def update_session_title(session_id: str, title:str):
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE sessions SET title = ?, updated_at = datetime('now', 'localtime')
        WHERE id = ?
    """, (title, session_id))
    conn.commit()
    conn.close()

def auto_title_session(session_id: str, model: str =DEFAULT_MODEL):
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT content FROM conversations
        WHERE session_id = ? AND role = 'user'
        ORDER BY id ASC
        LIMIT 1
    """, (session_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return
    
    first_message = row["content"]

    try:
        response = ollama.chat(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": f"以下のメッセージを20文字以内の会話タイトルにしてください。タイトルだけ返してください。\n\n{first_message}"
                }
            ]
        )
        title = response.message.content.strip()

        title = title[:50] if len(title) > 50 else title
        update_session_title(session_id, title)
    except Exception:
        pass
                    
