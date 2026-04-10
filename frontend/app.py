import streamlit as st
import requests
from pathlib import Path

API_BASE = "http://localhost:8000"

def api_get(path: str) -> dict | list | None:
    try:
        res = requests.get(f"{API_BASE}{path}", timeout=10)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        st.error(f"APIエラー: {e}")
        return None

def api_post(path: str, data: dict) -> dict | None:
    try:
        res = requests.post(f"{API_BASE}{path}", json=data, timeout=120)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        st.error(f"APIエラー: {e}")
        return None
    
def api_delete(path: str) -> bool:
    try:
        res = requests.delete(f"{API_BASE}{path}", timeout=10)
        res.raise_for_status()
        return True
    except Exception as e:
        st.error(f"APIエラー: {e}")
        return False
    
def api_upload(path: str, file_bytes: bytes, filename: str, message: str, use_search: bool) -> dict | None:

    try:
        res = requests.post(
            f"{API_BASE}{path}",
            files={"file": (filename, file_bytes)},
            data={
                "message": message,
                "use_search": str(use_search).lower(),
            },
            timeout=120
        )
        res.raise_for_status()
        return res.json()
    except Exception as e:
        st.error(f"アップロードエラー: {e}")
        return None

def init_session_state():
    if "current_session_id" not in st.session_state:
        st.session_state.current_session_id = None
    if "use_search" not in st.session_state:
        st.session_state.use_search = False
    if "use_thinking" not in st.session_state:
        st.session_state.use_thinking = False
    if "messages" not in st.session_state:
        st.session_state.messages = []

def render_sidebar():
    with st.sidebar:
        st.title("LLM Chat")
        st.divider()

        if st.button("+ 新しい会話", use_container_width=True, type="primary"):
            result = api_post("/sessions", {"title": "新しい会話", "model": "gemma4:e4b"})
            if result:
                st.session_state.current_session_id = result["id"]
                st.session_state.messages = []
                st.rerun()
        st.divider()

        st.subheader("会話履歴")
        sessions = api_get("/sessions") or []

        for session in sessions:
            is_current = session["id"] == st.session_state.current_session_id

            col1, col2 = st.columns([4, 1])
            with col1:
                if st.button(
                    session["title"],
                    key=f"session_{session['id']}",
                    use_container_width=True,
                    type="secondary" if is_current else "tertiary"
                ):
                    st.session_state.current_session_id = session["id"]

                    msgs = api_get(f"/sessions/{session['id']}/messages") or []
                    st.session_state.messages = msgs
                    st.rerun()
            with col2:
                if st.button("🗑", key=f"del_{session['id']}"):
                    if api_delete(f"/sessions/{session['id']}"):
                        if st.session_state.current_session_id == session['id']:
                            st.session_state.current_session_id = None
                            st.session_state.messages = []
                        st.rerun()
        st.divider()

        st.subheader("設定")

        st.session_state.use_search = st.toggle(
            "ドキュメント検索",
            value=st.session_state.use_search,
            help="ONにするとdocsフォルダ内のファイルを検索ツールとして使用する"
        )

        st.session_state.use_thinking = st.toggle(
            "Thinking モード",
            value=st.session_state.use_thinking,
            help="ONにするとモデルの思考プロセスを表示する (thinking対応モデルのみ) "
        )

        st.divider()
        st.subheader("記憶")
        if st.button("記憶を確認", use_container_width=True):
            st.session_state.show_memories = True
        
        if st.session_state.get("show_memories"):
            memories = api_get("/memories") or []
            if memories:
                for mem in memories[:10]:
                    with st.expander(f"[{mem['category']}] {mem['content'][:30]}..."):
                        st.write(mem["content"])
                        st.caption(f"重要度: {mem['importance']} | アクセス数: {mem['access_count']}")
                        if st.button("削除", key=f"del_mem_{mem['id']}"):
                            api_delete(f"/memories/{mem['id']}")
                            st.rerun()
            else:
                st.info("記憶はまだありません")

def render_chat():
    session_id = st.session_state.current_session_id

    if not session_id:
        st.markdown("""
        ## ようこそ！

        左のサイドバーから **「＋ 新しい会話」** をクリックして会話を始めましょう。

        **機能紹介:**
        - ドキュメント検索（サイドバーでON/OFF可）
        - 長期記憶（重要な情報を自動で覚える）
        - ファイル添付（CSV, PDF, TXT, PNG, JPG, MP4）
        - Thinking モード（思考プロセスを表示）
        """)
        return
    
    for msg in st.session_state.messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")

        with st.chat_message(role):
            st.write(content)

    uploaded_file = st.file_uploader(
        "ファイルを添付",
        type=["csv", "pdf", "txt", "png", "jpg", "jpeg", "mp4"],
        label_visibility="collapsed",
        key=f"upload_{session_id}"
    )

    user_input = st.chat_input("メッセージを入力...", key=f"input_{session_id}")

    if user_input:
        with st.chat_message("user"):
            st.write(user_input)
            if uploaded_file:
                st.caption(f"📎 {uploaded_file.name}")

        with st.chat_message("assistant"):
            with st.spinner("考え中..."):

                if uploaded_file:
                    file_bytes = uploaded_file.read()
                    result = api_upload(
                        path=f"/sessions/{session_id}/upload",
                        file_bytes=file_bytes,
                        filename=uploaded_file.name,
                        message=user_input,
                        use_search=st.session_state.use_search,
                    )
                    if result:
                        response_text = result["message"]
                        tools_used = []
                        thinking_text = ""
                    else:
                        return

                else:
                    result = api_post(
                        f"/sessions/{session_id}/chat",
                        {
                            "message": user_input,
                            "use_search": st.session_state.use_search,
                            "use_thinking": st.session_state.use_thinking,
                        }
                    )
                    if result:
                        response_text = result["response"]
                        tools_used = result.get("tools_used", [])
                        thinking_text = result.get("thinking", "")
                        search_result_text = result.get("search_result", "")
                    else:
                        return

                if thinking_text:
                    with st.expander("思考プロセス", expanded=False):
                        st.text(thinking_text)

                if search_result_text:
                    with st.expander("ドキュメント検索結果", expanded=False):
                        st.markdown(search_result_text)

                if tools_used:
                    st.caption(f"使用ツール: {', '.join(tools_used)}")

                st.write(response_text)
        st.session_state.messages.append({"role": "user", "content": user_input})
        st.session_state.messages.append({"role": "assistant", "content": response_text})

def main():
    st.set_page_config(
        page_title="LLM Chat",
        page_icon="",
        layout="wide",
    )

    init_session_state()
    render_sidebar()
    render_chat()

if __name__=="__main__":
    main()