# ---- LLM設定 ----
# デフォルトで使用するollamaモデル
DEFAULT_MODEL = "gemma4:e4b"
# セッション作成時のデフォルトタイトル
DEFAULT_SESSION_TITLE = "新しい会話"

# ---- 記憶管理 ----
# 短期記憶として保持する会話のターン数（user+assistantで1ターン）
MAX_SHORT_TERM_TURNS = 8
# この件数を超えたら古い会話をエピソード化する
COMPRESS_THRESHOLD = 20
# 長期記憶のデフォルト重要度スコア（1〜10）
DEFAULT_IMPORTANCE = 5

# ---- エージェント設定 ----
# ツール呼び出しループの最大回数（無限ループ防止）
MAX_TOOL_ITERATIONS = 10
