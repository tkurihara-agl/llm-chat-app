# Pythonプログラミングのコツ

## リスト内包表記

Pythonではリストを簡潔に生成できる「リスト内包表記」が使えます。

```python
# 通常の書き方
squares = []
for i in range(10):
    squares.append(i ** 2)

# リスト内包表記
squares = [i ** 2 for i in range(10)]

# 条件付き
even_squares = [i ** 2 for i in range(10) if i % 2 == 0]
```

## 辞書の便利な操作

```python
# 辞書の結合（Python 3.9+）
dict1 = {"a": 1, "b": 2}
dict2 = {"c": 3, "d": 4}
merged = dict1 | dict2

# デフォルト値付き取得
value = my_dict.get("key", "デフォルト値")

# 辞書内包表記
squared_dict = {k: v ** 2 for k, v in numbers.items()}
```

## エラーハンドリングのベストプラクティス

```python
# 具体的な例外を指定する（Exception は避ける）
try:
    result = int("abc")
except ValueError as e:
    print(f"変換エラー: {e}")
except TypeError as e:
    print(f"型エラー: {e}")
finally:
    print("必ず実行される")
```

## with文（コンテキストマネージャ）

ファイル操作やDB接続は with 文を使うと安全に閉じられます。

```python
# ファイルを安全に開く（エラーが起きても自動でクローズ）
with open("file.txt", "r", encoding="utf-8") as f:
    content = f.read()
```

## f文字列（フォーマット文字列）

```python
name = "太郎"
age = 25
print(f"名前: {name}, 年齢: {age}歳")

# 数値のフォーマット
price = 1234567
print(f"価格: {price:,}円")  # 1,234,567円

# 小数点
pi = 3.14159
print(f"π ≈ {pi:.2f}")  # π ≈ 3.14
```

## よくあるパフォーマンスのコツ

1. **リストの結合**: `"".join(list)` は `+` より高速
2. **in演算子**: リストより set の方が検索が速い（O(1) vs O(n)）
3. **ジェネレータ**: 大量データは list より generator で処理する
4. **関数のローカル変数**: グローバル変数より高速にアクセスできる
