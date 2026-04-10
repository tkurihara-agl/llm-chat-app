import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "chat.db"

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # セッションテーブルを作成
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id         TEXT PRIMARY KEY,
            title      TEXT NOT NULL DEFAULT '新しい会話',
            model      TEXT NOT NULL DEFAULT 'gemma4:e4b',
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # 会話履歴テーブル
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT    NOT NULL,
            role       TEXT    NOT NULL,
            content    TEXT    NOT NULL,
            has_file   INTEGER DEFAULT 0,
            created_at TEXT    DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        )
    """)

    # アップロードファイルテーブル
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS uploaded_files (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id  TEXT    NOT NULL,
            filename    TEXT    NOT NULL,
            filetype    TEXT    NOT NULL,
            content     TEXT,
            filepath    TEXT,
            created_at  TEXT    DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        )
    """)

    # 長期記憶テーブル
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            content      TEXT    NOT NULL,
            category     TEXT    DEFAULT 'general',
            importance   INTEGER DEFAULT 5,
            session_id   TEXT,
            created_at   TEXT    DEFAULT (datetime('now', 'localtime')),
            last_accessed TEXT,
            access_count  INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
        USING fts5(content, content='memories', content_rowid='id', tokenize='trigram')
    """)

    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS memories_ai
        AFTER INSERT ON memories BEGIN
            INSERT INTO memories_fts(rowid, content) VALUES (new.id, new.content);
        END
    """)
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS memories_ad
        AFTER DELETE ON memories BEGIN
            INSERT INTO memories_fts(memories_fts, rowid, content)
            VALUES ('delete', old.id, old.content);
        END
    """)

    # エピソード記憶テーブル
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS episodes (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id    TEXT    NOT NULL,
            summary       TEXT    NOT NULL,
            keywords      TEXT,
            message_count INTEGER DEFAULT 0,
            created_at    TEXT    DEFAULT (datetime('now', 'localtime'))
        )
    """)

    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS episodes_fts
        USING fts5(text, content='', tokenize='trigram')
    """)

    conn.commit()
    conn.close()