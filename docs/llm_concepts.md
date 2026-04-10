# LLM（大規模言語モデル）の基本概念

## LLMとは

LLM（Large Language Model）は大量のテキストデータで学習された言語モデルです。
ChatGPTやGeminiなどがLLMを使ったサービスの代表例です。

## 主要なモデルの種類

| モデル | 提供元 | 特徴 |
|--------|--------|------|
| GPT-4o | OpenAI | 高精度、マルチモーダル |
| Claude | Anthropic | 長文処理が得意 |
| Gemini | Google | 画像・動画対応 |
| Gemma | Google | 軽量、ローカル実行可 |
| Llama | Meta | オープンソース |

## プロンプトエンジニアリング

LLMに良い回答をさせるためのプロンプト設計技術です。

### システムプロンプト
LLMの役割や制約を定義します。
```
あなたはPythonの専門家です。
コードの質問に丁寧に答えてください。
```

### Few-shot プロンプティング
例を示すことで精度が上がります。
```
Q: リストを逆順にするには？
A: list.reverse() または list[::-1]

Q: 辞書のキー一覧を取得するには？
A:
```

### Chain-of-Thought（CoT）
「ステップを踏んで考えてください」と指示すると推論精度が上がります。

## RAG（Retrieval-Augmented Generation）

外部の情報を検索してLLMに渡す手法です。

1. ユーザーの質問をベクトル化
2. ベクトルDBから類似文書を検索
3. 検索結果をプロンプトに追加してLLMに渡す

## エージェント

ツールを使ってタスクを自律的に実行するLLMシステムです。

```
LLM → ツール呼び出し → 結果取得 → LLM → 最終回答
```

## トークンとコンテキストウィンドウ

- **トークン**: LLMが処理するテキストの単位（日本語1文字≒1-2トークン）
- **コンテキストウィンドウ**: 一度に処理できるトークンの上限
- 上限を超えると古い会話は無視される

## Thinking（思考）モード

一部のモデルは回答前に思考プロセスを出力します。
複雑な推論が必要なタスクで精度が上がります。

対応モデル例:
- gemma4（Googleの軽量マルチモーダルモデル）
- qwen3.5（Alibaba製）
- gpt-oss

## ollamaでのローカル実行

```bash
# モデルをダウンロード
ollama pull gemma4:e4b

# チャット
ollama run gemma4:e4b

# Pythonから使う
import ollama
response = ollama.chat(model="gemma4:e4b", messages=[...])
```
