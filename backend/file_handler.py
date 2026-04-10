import base64
import io
from pathlib import Path
from typing import Optional
import tempfile
import os

def extract_text_from_txt(content: bytes) -> str:
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("shift-jis", errors="replace")

def extract_text_from_csv(content: bytes) -> str:
    try: 
        import pandas as pd

        df = pd.read_csv(io.BytesIO(content), encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(io.BytesIO(content), encoding="shift-jis")
    except Exception as e:
        return f"CSVの読み取りエラー: {e}"
    
    total_rows = len(df)
    if total_rows > 50:
        df = df.head(50)
        note = f"\n (全{total_rows}行のうち先頭50行を表示) "
    else:
        note = ""
    
    return f"【CSVデータ】 {len(df.columns)}列 x {total_rows}行{note}\n\n{df.to_string(index=False)}"

def extract_text_from_pdf(content: bytes) -> str:
    try:
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(content))
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text.strip():
                pages.append(f"--- ページ {i+1} ---\n{text}")
        
        if not pages:
            return "PDFからテキストを抽出できませんでした (スキャンPDFの可能性があります)。"
        return f"【PDFドキュメント】 {len(reader.pages)}ページ\n\n" + "\n".join(pages)

    except ImportError:
        return "PDFの処理にはpypdfが必要です: pip install pypdf"
    except Exception as e:
        return f"PDFの読み取りエラー: {e}"

def encode_image_to_base64(content: bytes) -> str:
    return base64.b64encode(content).decode("utf-8")

def extract_frames_from_video(content: bytes, num_frames: int = 3) -> list[str]:
    try:
        import cv2
        import numpy as np

        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            cap = cv2.VideoCapture(tmp_path)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)

            if total_frames == 0:
                return []
            
            indices = [int(total_frames * i / num_frames) for i in range(num_frames)]
            frames_b64 = []

            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ret, frame = cap.read()
                if not ret:
                    continue

                _, buffer = cv2.imencode(".jpg", frame)
                b64 = base64.b64encode(buffer.tobytes()).decode("utf-8")
                frames_b64.append(b64)

            cap.release()
            return frames_b64
        
        finally:
            os.unlink(tmp_path)
    except ImportError:
        return []
    except Exception:
        return []

def process_file(filename: str, content: bytes) -> dict:
    ext = Path(filename).suffix.lower()

    if ext == ".txt":
        text = extract_text_from_txt(content)
        return {
            "filetype": "text",
            "text": text,
            "images": [],
            "summary": f"TXTファイル「{filename}」を読み込みました ({len(text)}文字)"
        }
    
    elif ext == ".csv":
        text = extract_text_from_csv(content)
        return {
            "filetype": "text",
            "text": text,
            "images": [],
            "summary": f"CSVファイル「{filename}」を読み込みました ({len(text)})文字"
        }

    elif ext == ".pdf":
        text = extract_text_from_pdf(content)
        return {
            "filetype": "text",
            "text": text,
            "images": [],
            "summary": f"PDFファイル「{filename}」を読み込みました"
        }
    
    elif ext in (".png", ".jpg", ".jpeg"):
        b64 = encode_image_to_base64(content) 
        return {
            "filetype": "image",
            "text": "",
            "images": [b64],
            "summary": f"画像「{filename}」を読み込みました ({len(content):,} bytes) "
        }
    
    elif ext == ".mp4":
        frames = extract_frames_from_video(content, num_frames=3)
        if frames:
            return {
                "filetype": "video",
                "text": "",
                "images": frames,
                "summary": f"動画「{filename}」から{len(frames)}枚のフレームを抽出しました"
            }
        else:
            return {
                "filetype": "video",
                "text": f"動画ファイル「{filename}」が添付されました (フレーム抽出には opencv-python が必要です)",
                "images": [],
                "summary": f"動画「{filename}」を受け取りましたが、フレーム抽出できませんでした"
            }
        
    else:
        return {
            "filetype": "unknown",
            "text": f"未対応のファイル形式です: {ext}",
            "images": [],
            "summary": f"「{filename}」は未対応の形式です"
        }

def save_uploaded_file(session_id: str, filename:str, content: bytes, file_data: dict) -> int:
    from database import get_connection

    filetype = file_data["filetype"]
    db_content = None
    db_filepath = None

    if filetype == "text":
        db_content = file_data["text"]
    else:
        upload_dir = Path(__file__).parent.parent / "uploads" / session_id
        upload_dir.mkdir(parents=True, exist_ok=True)

        filepath = upload_dir / filename
        filepath.write_bytes(content)
        db_filepath = str(filepath)
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO uploaded_files (session_id, filename, filetype, content, filepath)
        VALUES (?, ?, ?, ?, ?)
    """, (session_id, filename, filetype, db_content, db_filepath))
    file_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return file_id

def load_uploaded_file(file_id: int) -> dict | None:
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT filename, filetype, content, filepath
        FROM uploaded_files WHERE id = ?
    """, (file_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None
    
    filetype = row["filetype"]
    filename = row["filename"]

    if filetype == "text":
        return {
            "filetype": "text",
            "text": row["content"] or "",
            "images": [],
            "summary": f"「{filename}」(保存済みテキスト)"
        }
    
    elif filetype == "image":
        filepath = Path(row["filepath"])
        if not filepath.exists():
            return None
        b64 = encode_image_to_base64(filepath.read_bytes())
        return {
            "filetype": "image",
            "text": "",
            "images": [b64],
            "summary": f"「{filename}」(保存済み画像)"
        }
    
    elif filetype == "video":
        filepath = Path(row["filepath"])
        if not filepath.exists():
            return None
        
        frames = extract_frames_from_video(filepath.read_bytes(), num_frames=3)
        return {
            "filetype": "video",
            "text": "",
            "images": frames,
            "summary": f"「{filename}」(保存済み動画)"
        }
    
    return None
