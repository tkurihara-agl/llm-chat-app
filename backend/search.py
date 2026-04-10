from pathlib import Path

DOCS_DIR = Path(__file__).parent.parent / "docs"

SEARCH_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "list_docs",
            "description": "docsフォルダ内のドキュメント一覧を取得する。どんな資料があるか確認するときに使う。",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_by_filename",
            "description": "ファイル名にキーワードが含まれるドキュメントを検索する。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "ファイル名に含まれるキーワード (例: 'python' , 'git', 'api')"
                    }
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_by_content",
            "description": "ドキュメントの中身をキーワードで検索する。ヒットした行の前後の文脈も返す。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "検索するキーワード（例: 'エラー処理', 'データベース', 'API'）"
                    },
                    "context_lines": {
                        "type": "integer",
                        "description": "ヒットした行の前後何行を返すか（デフォルト: 3）"
                    }
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_doc",
            "description": "指定したドキュメントの全内容を読む。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "読むファイル名（例: 'python_basics.md'）"
                    }
                },
                "required": ["filename"]
            }
        }
    }
]

def list_docs() -> str:
    if not DOCS_DIR.exists():
        return "docsフォルダが見つかりません。"
    
    files =sorted(DOCS_DIR.glob("*.txt")) + sorted(DOCS_DIR.glob("*.md"))

    if not files:
        return "ドキュメントが見つかりませんでした。"
    
    lines = []
    for f in files:
        size = f.stat().st_size
        lines.append(f"- {f.name} ({size:,} bytes)")
    
    return f"ドキュメント一覧 ({len(files)}件) :\n" + "\n".join(lines)

def search_by_filename(keyword: str) -> str:
    if not DOCS_DIR.exists():
        return "docsフォルダが見つかりません。"
    
    keyword_lower = keyword.lower()
    files = sorted(DOCS_DIR.glob("*.txt")) + sorted(DOCS_DIR.glob("*.md"))
    matched = [f for f in files if keyword_lower in f.name.lower()]

    if not matched:
        return f"ファイル名に '{keyword}' を含むドキュメントは見つかりませんでした。"
    lines = [f"- {f.name}" for f in matched]
    return f"ファイル名に '{keyword}' を含むドキュメント ({len(matched)}件) :\n" + "\n".join(lines)

def search_by_content(keyword: str, context_lines: int = 3) -> str:
    if not DOCS_DIR.exists():
        return "docsフォルダが見つかりません"
    
    keyword_lower = keyword.lower()
    results = []
    files = sorted(DOCS_DIR.glob("*.txt")) + sorted(DOCS_DIR.glob("*.md"))

    for filepath in files:
        try:
            content = filepath.read_text(encoding="utf-8")
        except Exception:
            continue
        
        lines = content.split("\n")
        hit_indices = [i for i, line in enumerate(lines) if keyword_lower in line.lower()]

        if not hit_indices:
            continue

        ranges = []
        for idx in hit_indices:
            start = max(0, idx - context_lines)
            end = min(len(lines), idx + context_lines + 1)
            ranges.append((start, end))

        merged = []
        for start, end in sorted(ranges):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append([start, end])
        
        file_results = []
        hit_set = set(hit_indices)

        for start, end in merged:
            chunk_lines = []
            for i in range(start, end):
                marker = "→ " if i in hit_set else "  "
                chunk_lines.append(f"{marker}{i+1:3d}: {lines[i]}")
            
            file_results.append("\n".join(chunk_lines))
        
        if file_results:
            results.append(
                f"\n【{filepath.name}】 ({len(hit_indices)}件ヒット) \n" +
                "\n---\n".join(file_results)
            )
        
    if not results:
        return f"'{keyword}' を含む箇所は見つかりませんでした。"
    
    header = f"'{keyword}' の検索結果 ({len(results)}ファイルでヒット) :"
    return header + "\n".join(results)

def read_doc(filename: str) -> str:
    filepath = DOCS_DIR / filename
    
    if not filepath.exists():
        files = sorted(DOCS_DIR.glob("*.txt")) + sorted(DOCS_DIR.glob("*.md"))
        candidates = [f.name for f in files if filename.lower() in f.name.lower()]
        if candidates:
            return f"'{filename}' は見つかりませんでした。もしかして: {', '.join(candidates)}"
        return f"'{filename}' は見つかりませんでした。list_docs で確認してください。"
    
    try:
        content = filepath.read_text(encoding="utf-8")
        return f"【{filename}】 ({len(content):,}文字) \n\n{content}"
    except Exception as e:
        return f"ファイルの読み取りエラー: {e}"

SEARCH_TOOL_FUNCTIONS = {
    "list_docs": lambda args: list_docs(),
    "search_by_filename": lambda args: search_by_filename(args["keyword"]),
    "search_by_content": lambda args: search_by_content(
                                args["keyword"],
                                args.get("context_lines", 3)
                            ),
    "read_doc": lambda args: read_doc(args["filename"]),
}
