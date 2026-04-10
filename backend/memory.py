import json
import ollama
from database import get_connection
from config import MAX_SHORT_TERM_TURNS, COMPRESS_THRESHOLD, DEFAULT_IMPORTANCE, DEFAULT_MODEL

# 短期記憶

def get_recent_messages(session_id: str, limit: int = MAX_SHORT_TERM_TURNS * 2) -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT role, content
        FROM conversations
        WHERE session_id = ?
        ORDER BY created_at DESC
        LIMIT ?
    """, (session_id, limit))
    rows = cursor.fetchall()
    conn.close()

    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]

def save_message(session_id: str, role: str, content: str, has_file: bool = False):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO conversations (session_id, role, content, has_file)
        VALUES(?, ?, ?, ?)
    """, (session_id, role, content, 1 if has_file else 0))

    cursor.execute("""
        UPDATE sessions SET updated_at = datetime('now', 'localtime')
        WHERE id = ?
    """, (session_id,))

    conn.commit()
    conn.close()

def get_message_count(session_id: str) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM conversations WHERE session_id = ?", (session_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count

# 長期記憶

def search_memories(query: str, limit: int = 5) -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # まずFTS5で検索
        cursor.execute("""
            SELECT m.id, m.content, m.category, m.importance, m.access_count
            FROM memories m
            JOIN memories_fts fts ON m.id = fts.rowid
            WHERE memories_fts MATCH ?
            ORDER BY m.importance DESC
            LIMIT ?
        """, (query, limit))
        rows = cursor.fetchall()

        # FTS5でヒットしなければLIKE検索にフォールバック
        if not rows:
            cursor.execute("""
                SELECT id, content, category, importance, access_count
                FROM memories
                WHERE content LIKE ?
                ORDER BY importance DESC
                LIMIT ?
            """, (f"%{query}%", limit))
            rows = cursor.fetchall()

        # アクセスカウントを更新する
        if rows:
            ids = [row["id"] for row in rows]
            placeholders = ",".join("?" * len(ids))
            cursor.execute(f"""
                UPDATE memories
                SET access_count = access_count + 1,
                    last_accessed = datetime('now', 'localtime')
                WHERE id IN ({placeholders})
            """, ids)
            conn.commit()

        return [dict(row) for row in rows]
    except Exception:
        return []
    finally:
        conn.close()

def save_memory(content: str, category: str = "general", importance: int = DEFAULT_IMPORTANCE, session_id: str = None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO memories (content, category, importance, session_id)
        VALUES (?, ?, ?, ?)
    """, (content, category, importance, session_id))
    conn.commit()
    conn.close()

def get_all_memories(limit: int = 100) -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, content, category, importance, created_at, access_count
        FROM memories
        ORDER BY importance DESC, created_at DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_memory(memory_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    conn.commit()
    conn.close()

# エピソード記憶
def search_episodes(query: str, limit: int = 3) -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # まずFTS5で検索
        cursor.execute("""
            SELECT e.id, e.session_id, e.summary, e.keywords, e.message_count
            FROM episodes e
            JOIN episodes_fts fts ON e.id = fts.rowid
            WHERE episodes_fts MATCH ?
            ORDER BY e.created_at DESC
            LIMIT ?
        """, (query, limit))
        rows = cursor.fetchall()

        # FTS5でヒットしなければLIKE検索にフォールバック
        if not rows:
            cursor.execute("""
                SELECT id, session_id, summary, keywords, message_count
                FROM episodes
                WHERE summary LIKE ? OR keywords LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (f"%{query}%", f"%{query}%", limit))
            rows = cursor.fetchall()

        return [dict(row) for row in rows]
    except Exception:
        return []
    finally:
        conn.close()

def save_episode(session_id: str, summary: str, keywords: str, message_count: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO episodes (session_id, summary, keywords, message_count)
        VALUES (?, ?, ?, ?)
    """, (session_id, summary, keywords, message_count))

    episode_id = cursor.lastrowid
    cursor.execute("""
        INSERT INTO episodes_fts (rowid, text) VALUES (?, ?)
    """, (episode_id, summary + " " + (keywords or "")))

    conn.commit()
    conn.close()

def delete_old_messages(session_id: str, keep_last: int = MAX_SHORT_TERM_TURNS * 2):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id FROM conversations
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT ?
    """, (session_id, keep_last))
    rows = cursor.fetchall()

    if rows:
        min_id = min(row["id"] for row in rows)
        cursor.execute("""
            DELETE FROM conversations
            WHERE session_id = ? AND id < ?
        """, (session_id, min_id))
        conn.commit()

    conn.close()

# 会話圧縮

def maybe_compress(session_id: str, model: str = DEFAULT_MODEL):
    count = get_message_count(session_id)
    if count <= COMPRESS_THRESHOLD:
        return

    conn = get_connection()
    cursor = conn.cursor()

    keep = MAX_SHORT_TERM_TURNS * 2
    cursor.execute("""
        SELECT id, role, content FROM conversations
        WHERE session_id = ?
        ORDER BY id ASC
        LIMIT ?
    """, (session_id, count - keep))
    old_messages = cursor.fetchall()
    conn.close()

    if not old_messages:
        return

    conversation_text = "\n".join(
        f"{row['role']}: {row['content'][:200]}"
        for row in old_messages
    )

    # LLMで要約とキーワードを生成（JSON形式）
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "会話を日本語で要約し、JSON形式で返してください。\n"
                        '{"summary": "要約文", "keywords": "キーワード1 キーワード2 キーワード3"}'
                    )
                },
                {
                    "role": "user",
                    "content": f"以下の会話を要約してください:\n\n{conversation_text}"
                }
            ],
            format="json"
        )

        result = json.loads(response.message.content)
        summary = result.get("summary", "会話の要約")
        keywords = result.get("keywords", "")

    except Exception:
        summary = f"セッション {session_id} の会話（{len(old_messages)}件）"
        keywords = ""

    save_episode(session_id, summary, keywords, len(old_messages))
    delete_old_messages(session_id, keep_last=keep)

# 記憶の文字列フォーマット

def format_memories_for_prompt(memories: list[dict]) -> str:
    if not memories:
        return ""
    lines = [f"- {m['content']} (重要度: {m['importance']})" for m in memories]
    return "【記憶している情報】\n" + "\n".join(lines)

def format_episodes_for_prompt(episodes: list[dict]) -> str:
    if not episodes:
        return ""
    lines = [f"- {e['summary']}" for e in episodes]
    return "【過去の会話の要約】\n" + "\n".join(lines)

MEMORY_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "recall_memories",
            "description": "ユーザーに関する記憶と過去の会話要約を検索する。キーワードを指定して関連する情報を取得する。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "検索するキーワード（例: '名前', 'Python', '仕事', '趣味'）"
                    }
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_memories",
            "description": "保存前に既存の記憶を確認する。キーワードで検索して、同じ内容が既に記憶されていないかチェックする。save_memoryの前に必ず呼ぶこと。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "検索するキーワード（例: '名前', 'Python', '仕事'）"
                    }
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": "ユーザーが明示的に述べた事実のみを長期記憶に保存する。推測や解釈は含めず、ユーザーの発言に基づく事実だけを簡潔に記録する。1つの事実につき1回呼ぶ。保存前にcheck_memoriesで重複を確認すること。",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "ユーザーが述べた事実を簡潔にまとめた内容。推測や補足は含めない。（例: '名前は田中太郎', 'Pythonを学習中', '仕事はWebエンジニア'）"
                    },
                    "category": {
                        "type": "string",
                        "description": "カテゴリ（name/preference/work/hobby/tech/general）"
                    },
                    "importance": {
                        "type": "integer",
                        "description": "重要度（1-10、高いほど重要。名前は10、好みは7、雑談は3程度）"
                    }
                },
                "required": ["content", "category", "importance"]
            }
        }
    }
]


def _execute_recall_memories(keyword: str) -> str:

    keywords = [keyword]

    split_words = [w for w in keyword.split() if len(w) >= 2]
    if len(split_words) <= 1 and len(keyword) >= 4:
        mid = len(keyword) // 2
        split_words = [keyword[:mid], keyword[mid:]]
    keywords.extend(w for w in split_words if w != keyword)

    all_memories = {}
    all_episodes = {}
    for kw in keywords:
        for m in search_memories(kw, limit=5):
            all_memories[m["id"]] = m
        for e in search_episodes(kw, limit=3):
            all_episodes[e["id"]] = e

    parts = []
    if all_memories:
        lines = [f"- [{m['category']}] {m['content']}（重要度: {m['importance']}）"
                 for m in all_memories.values()]
        parts.append(f"【記憶】（{len(all_memories)}件）:\n" + "\n".join(lines))
    if all_episodes:
        lines = [f"- {e['summary']}" for e in all_episodes.values()]
        parts.append(f"【過去の会話】（{len(all_episodes)}件）:\n" + "\n".join(lines))

    if not parts:
        return f"'{keyword}' に関する記憶は見つかりませんでした。"
    return "\n\n".join(parts)

def _execute_check_memories(keyword: str) -> str:
    """既存の記憶をキーワードで検索して結果を返す"""
    results = search_memories(keyword, limit=5)
    if not results:
        return f"'{keyword}' に関する記憶はありません。新しく保存できます。"
    lines = [f"- [{r['category']}] {r['content']}（重要度: {r['importance']}）" for r in results]
    return f"'{keyword}' に関する既存の記憶（{len(results)}件）:\n" + "\n".join(lines)


def _execute_save_memory(content: str, category: str, importance: int) -> str:
    """記憶ツールの実行関数（LLMに結果を返すため文字列で返す）"""
    save_memory(content=content, category=category, importance=importance)
    return f"記憶しました: [{category}] {content}（重要度: {importance}）"


# ツール名 → 関数のマッピング
MEMORY_TOOL_FUNCTIONS = {
    "recall_memories": lambda args: _execute_recall_memories(args["keyword"]),
    "check_memories": lambda args: _execute_check_memories(args["keyword"]),
    "save_memory": lambda args: _execute_save_memory(
        args["content"],
        args.get("category", "general"),
        args.get("importance", 5),
    ),
}