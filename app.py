import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from agent.graph import build_travel_agent
    from agent.prompts import SYSTEM_PROMPT
except ModuleNotFoundError as e:
    if "pydantic_v1" in str(e):
        st.error(
            "**Dependency error:** Old `langgraph` is incompatible with current `langchain-core`. "
            "Run in your terminal: `pip install -U \"langgraph>=1.0\"` then restart Streamlit."
        )
        st.stop()
    raise

try:
    from google.api_core.exceptions import ResourceExhausted
except ImportError:
    ResourceExhausted = None

import chat_history as ch

NEW_CHAT_ID = "__new__"
MAX_TITLE_LEN = 40


def _title_from_messages(messages) -> str:
    for m in messages:
        if isinstance(m, HumanMessage) and getattr(m, "content", None):
            text = (m.content or "").strip().replace("\n", " ")[:MAX_TITLE_LEN]
            return text or "New chat"
    return "New chat"


if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = [SystemMessage(content=SYSTEM_PROMPT)]
if "last_sidebar_selection" not in st.session_state:
    st.session_state.last_sidebar_selection = NEW_CHAT_ID

# Apply pending sidebar selection before the radio is rendered (Streamlit forbids changing widget key after render)
pending = st.session_state.pop("pending_sidebar_chat_id", None)
if pending is not None:
    st.session_state.sidebar_chat_choice = pending

chats = ch.list_chats()
option_ids = [NEW_CHAT_ID] + [c["id"] for c in chats]

def _sidebar_label(oid: str) -> str:
    if oid == NEW_CHAT_ID:
        return "➕ New chat"
    for c in chats:
        if c["id"] == oid:
            title = (c["title"] or "Chat").strip()
            return title[:MAX_TITLE_LEN] + ("…" if len(title) > MAX_TITLE_LEN else "")
    return oid

with st.sidebar:
    st.markdown("### Chats")
    
    # Display each chat with a delete button
    for i, chat in enumerate(chats):
        col1, col2 = st.columns([5, 1])
        
        with col1:
            # Radio button for this chat
            is_selected = st.session_state.get("sidebar_chat_choice", NEW_CHAT_ID) == chat["id"]
            if st.button(
                _sidebar_label(chat["id"]),
                key=f"chat_{chat['id']}",
                type="primary" if is_selected else "secondary",
                use_container_width=True,
            ):
                st.session_state.sidebar_chat_choice = chat["id"]
                st.session_state.last_sidebar_selection = chat["id"]
                _, msgs = ch.load_chat_messages(chat["id"])
                st.session_state.current_chat_id = chat["id"]
                st.session_state.messages = msgs if msgs else [SystemMessage(content=SYSTEM_PROMPT)]
                st.rerun()
        
        with col2:
            # Delete button
            if st.button("🗑️", key=f"delete_{chat['id']}", help="Delete this chat"):
                ch.delete_chat(chat["id"])
                # If we deleted the current chat, switch to new chat
                if st.session_state.get("current_chat_id") == chat["id"]:
                    st.session_state.current_chat_id = None
                    st.session_state.sidebar_chat_choice = NEW_CHAT_ID
                    st.session_state.last_sidebar_selection = NEW_CHAT_ID
                    st.session_state.messages = [SystemMessage(content=SYSTEM_PROMPT)]
                st.rerun()
    
    # New chat button
    st.markdown("---")
    if st.button("➕ New chat", type="secondary", use_container_width=True):
        st.session_state.current_chat_id = None
        st.session_state.sidebar_chat_choice = NEW_CHAT_ID
        st.session_state.last_sidebar_selection = NEW_CHAT_ID
        st.session_state.messages = [SystemMessage(content=SYSTEM_PROMPT)]
        st.rerun()

st.title("✈️ Virtual Travel Assistant")

app = build_travel_agent()

for msg in st.session_state.messages:
    if isinstance(msg, SystemMessage):
        continue
    if isinstance(msg, HumanMessage):
        with st.chat_message("user"):
            st.markdown(msg.content)
    elif isinstance(msg, AIMessage):
        with st.chat_message("assistant"):
            st.markdown(msg.content)

user_input = st.chat_input("Type your message here...")

if user_input:
    st.session_state.messages.append(HumanMessage(content=user_input))

    with st.chat_message("user"):
        st.markdown(user_input)

    with st.spinner("Searching and generating response…"):
        try:
            result = app.invoke({"messages": st.session_state.messages})
        except Exception as e:
            err_str = str(e)
            is_quota = (
                (ResourceExhausted is not None and isinstance(e, ResourceExhausted))
                or "RESOURCE_EXHAUSTED" in err_str
                or "429" in err_str
            )
            if is_quota:
                err_msg = (
                    "**Gemini API quota exceeded** (free tier limit). You can:\n"
                    "- Wait a few minutes and try again (the app will try other models automatically), or\n"
                    "- Create a new API key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey) and set `GOOGLE_API_KEY` or `GEMINI_API_KEY` in your `.env`, then restart the app, or\n"
                    "- Try again later (daily limits reset)."
                )
            elif "NOT_FOUND" in err_str or "404" in err_str or "not found" in err_str.lower():
                err_msg = (
                    "**No Gemini model could be used.** The app tried several models (e.g. gemini-2.0-flash, gemini-2.5-flash, gemini-1.5-flash). "
                    "Check your API key at [aistudio.google.com](https://aistudio.google.com/apikey) and that generateContent is enabled for your key."
                )
            elif "API key required" in err_str or "GOOGLE_API_KEY" in err_str or "GEMINI_API_KEY" in err_str:
                err_msg = (
                    "**Gemini API key is not set.** Create a key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey), then either:\n"
                    "- Add a `.env` file in the project root with: `GOOGLE_API_KEY=your_key_here`, or\n"
                    "- Run in terminal: `export GOOGLE_API_KEY=your_key_here` before starting the app.\n\n"
                    "Restart the app after setting the key."
                )
            else:
                err_msg = f"Something went wrong: {e}"
            st.session_state.messages.append(AIMessage(content=err_msg))
            result = {"messages": st.session_state.messages}
            with st.chat_message("assistant"):
                st.markdown(err_msg)
            st.stop()

    st.session_state.messages = result["messages"]

    chat_id = st.session_state.current_chat_id
    created_new_chat = False
    if chat_id is None:
        chat_id = ch.create_chat_id()
        st.session_state.current_chat_id = chat_id
        st.session_state.last_sidebar_selection = chat_id
        st.session_state.pending_sidebar_chat_id = chat_id
        created_new_chat = True
    title = _title_from_messages(st.session_state.messages)
    ch.save_chat(chat_id, title, ch.messages_to_dicts(st.session_state.messages))

    last_ai = next(
        (m for m in reversed(result["messages"]) if isinstance(m, AIMessage) and m.content),
        None,
    )
    if last_ai:
        with st.chat_message("assistant"):
            st.markdown(last_ai.content)
    if created_new_chat:
        st.rerun()
