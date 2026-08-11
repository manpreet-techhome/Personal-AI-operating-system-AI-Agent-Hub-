"""Personal AI OS — interactive web UI (Streamlit).

Run:  streamlit run app.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st

from core import config, llm, audit, memory, approval as approval_sys
from core.agent import Agent
from core.tools import registry, email_tool, calendar_tool, tasks_tool
from core.tools import file_tool

st.set_page_config(page_title="Personal AI OS", page_icon="🤖",
                   layout="wide", initial_sidebar_state="expanded")

# ---------------------------------------------------------------------------
st.markdown("""
<style>
  .block-container {padding-top: 1.5rem;}
  .stChatInput textarea {font-size: 1.02rem;}
</style>
""", unsafe_allow_html=True)

# ---------------- session state ----------------
if "agent" not in st.session_state:
    st.session_state.agent = Agent()
if "messages" not in st.session_state:
    st.session_state.messages = memory.history()
if "plan" not in st.session_state:
    st.session_state.plan = []
if "pending" not in st.session_state:
    st.session_state.pending = None

agent: Agent = st.session_state.agent

# ---------------- sidebar ----------------
with st.sidebar:
    st.title("🤖 Personal AI OS")
    st.caption("Multi-tool autonomous AI agent · runs on your machine")

    llm_ok = llm.ollama_available()
    st.subheader("System Status")
    cols = st.columns(2)
    cols[0].metric("LLM", "🟢 Local" if llm_ok else "🟡 Lite")
    cols[1].metric("Model", config.LLM_MODEL.split(":")[0])
    st.progress(1.0 if llm_ok else 0.4, text="Ollama" if llm_ok else "Built-in fallback")

    st.subheader("Connected Tools")
    for t in registry.TOOLS:
        icon = {"LOW": "✅", "MEDIUM": "🟡", "HIGH": "🔒"}[t["risk"]]
        st.write(f"{icon} `{t['name']}`")

    if st.button("🗑 Clear chat history", use_container_width=True):
        memory.clear_chat()
        st.session_state.messages = []
        st.rerun()

st.title("🗂 Command Center")
st.caption("One agent for your emails, calendar, files, web research, GitHub and tasks — "
           "plans, executes, asks before sensitive actions, and logs everything.")

# ---------------- chat ----------------
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

user_input = st.chat_input("What would you like me to do?  e.g. 'Find my project report, summarize it and draft an email to my professor'")

# ---------------- pending approval ----------------
pending = agent.pending or st.session_state.pending
if pending:
    st.session_state.pending = pending
    st.warning(f"🔒 **Approval required** — this action is **{pending['risk']} risk**")
    with st.expander("Action details", expanded=True):
        st.markdown(f"**Tool:** `{pending['tool']}`")
        st.markdown(f"**Purpose:** {pending['desc']}")
        st.markdown(f"**Arguments:**\n```json\n{str(pending['args'])}\n```")
    c1, c2, c3 = st.columns([1, 1, 2])
    if c1.button("✅ Approve", use_container_width=True, type="primary"):
        answer = agent.approve()
        st.session_state.pending = None
        if answer:
            st.session_state.messages = memory.history()
            st.rerun()
        else:
            st.rerun()
    if c2.button("❌ Deny", use_container_width=True):
        answer = agent.deny()
        st.session_state.pending = None
        if answer:
            st.session_state.messages = memory.history()
            st.rerun()
        else:
            st.rerun()

# ---------------- process input ----------------
if user_input:
    st.session_state.messages = memory.history()
    with st.chat_message("user"):
        st.markdown(user_input)
    try:
        with st.spinner("Planning & executing…"):
            answer = agent.execute(user_input, st.session_state)
        if agent.pending:
            st.session_state.pending = agent.pending
            st.rerun()
        with st.chat_message("assistant"):
            st.markdown(answer)
        st.session_state.messages = memory.history()
    except Exception as e:
        st.error(f"Something went wrong: {e}")

# ---------------- tabs ----------------
tab_flow, tab_kb, tab_tasks, tab_log, tab_settings = st.tabs(
    ["🛠 Agent Workflow", "📚 Knowledge Base", "✅ Tasks", "📜 Activity Log", "⚙️ Settings"])

with tab_flow:
    st.subheader("Agent trace — USER REQUEST → INTENT → PLAN → TOOL → RESULT → NEXT ACTION")
    st.info("Only concise action traces are shown; private chain-of-thought is never exposed.")
    if agent.trace:
        for i, t in enumerate(agent.trace):
            color = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "⚪"}.get(t["risk"], "⚪")
            with st.container(border=True):
                cols = st.columns([1, 3])
                cols[0].markdown(f"**{color} {t['stage'].upper()}**")
                cols[1].markdown(f"**{t['name']}** — {t['note']}")
    else:
        st.write("No trace yet — send a request above.")

with tab_kb:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Add to knowledge base")
        uploaded = st.file_uploader("Upload a document (txt, md, pdf)", type=["txt", "md", "pdf"])
        if uploaded:
            raw = uploaded.read()
            if uploaded.name.lower().endswith(".pdf"):
                try:
                    from pypdf import PdfReader
                    import io
                    reader = PdfReader(io.BytesIO(raw))
                    content = "\n".join(p.extract_text() or "" for p in reader.pages)
                except Exception as e:
                    content = ""
                    st.error(f"Could not parse PDF: {e}")
            else:
                content = raw.decode("utf-8", errors="ignore")
            if content:
                res = file_tool.kb_add(uploaded.name, content)
                st.success(f"Indexed '{res['title']}' into the knowledge base")
        manual = st.text_area("…or paste text directly")
        manual_title = st.text_input("Title for pasted text")
        if st.button("Index pasted text") and manual and manual_title:
            file_tool.kb_add(manual_title, manual)
            st.success("Indexed!")
        st.caption(f"Indexed documents: {len(file_tool.kb_list())}")
    with c2:
        st.subheader("Ask your knowledge base (RAG)")
        kb_q = st.text_input("Question", placeholder="What technologies did I use in my final-year project?")
        if st.button("Search KB") and kb_q:
            with st.spinner("Embedding & retrieving…"):
                res = file_tool.kb_search(kb_q)
            if res["hits"]:
                for h in res["hits"]:
                    with st.container(border=True):
                        st.markdown(f"**{h['title']}**  (similarity {h['score']})")
                        st.write(h["snippet"])
            else:
                st.warning("No relevant chunks found. Add documents first.")

with tab_tasks:
    st.subheader("Task manager")
    tasks = tasks_tool.list_tasks()["tasks"]
    for t in tasks:
        c1, c2, c3 = st.columns([0.1, 4, 1])
        c1.write("☐" if not t["done"] else "☑")
        c2.markdown(f"{t['title']}  `{t['priority']}`")
        if not t["done"] and c3.button("Done", key=f"done_{t['id']}"):
            tasks_tool.complete(t["id"])
            st.rerun()
    st.divider()
    nc1, nc2, nc3 = st.columns([3, 1, 1])
    new_task = nc1.text_input("New task", label_visibility="collapsed", placeholder="Add a task…")
    prio = nc2.selectbox("Priority", ["medium", "high", "low"], label_visibility="collapsed")
    if nc3.button("Add") and new_task:
        tasks_tool.add(new_task, prio)
        st.rerun()

with tab_log:
    st.subheader("Activity log — every action is recorded")
    logs = audit.fetch(100)
    for entry in logs:
        icon = {"info": "•", "warn": "⚠️", "error": "🚨"}.get(entry["level"], "•")
        st.code(f"{entry['ts']}  {icon}  {entry['event']}", language=None)
    if st.button("Refresh log"):
        st.rerun()

with tab_settings:
    st.subheader("Risk & approval policy")
    policy = st.radio("MEDIUM-risk actions (files.create, tasks.add…):",
                      ["prompt", "always", "auto"],
                      index={"prompt": 0, "always": 1, "auto": 2}.get(
                          config.MEDIUM_RISK_POLICY, 0),
                      help="prompt=ask when agent flags it · always=ask every time · auto=never ask")
    if st.button("Save policy", use_container_width=True):
        import re
        path = Path(".") if str(Path.cwd()).endswith("Personal-AI-OS") else Path(__file__).resolve().parent
        env_path = path / ".env"
        text = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
        if "MEDIUM_RISK_POLICY=" in text:
            text = re.sub(r"MEDIUM_RISK_POLICY=.*", f"MEDIUM_RISK_POLICY={policy}", text)
        else:
            text += f"\nMEDIUM_RISK_POLICY={policy}\n"
        env_path.write_text(text, encoding="utf-8")
        config.MEDIUM_RISK_POLICY = policy
        st.success(f"Policy updated to '{policy}'. Restart the app to apply fully.")

    st.divider()
    st.subheader("Credentials")
    st.caption("Stored in `.env` (git-ignored). The app works fully offline without them. "
               "Add Gmail/Calendar/GitHub OAuth keys for real integrations.")
    st.code("OLLAMA_HOST / LLM_MODEL / GMAIL_* / CALENDAR_* / GITHUB_TOKEN", language=None)
    if st.button("⚠️ Show .env path"):
        st.write(str(Path(__file__).resolve().parent / ".env"))

    st.divider()
    st.subheader("About")
    st.write("""**Personal AI OS** — a multi-tool autonomous agent: intent understanding,
planner, tool registry, MCP-style tool layer, short & long-term memory, personal RAG
knowledge base, risk-based approval system, guardrails, and a full audit trail.
All LLM calls run on your machine via Ollama — zero API cost.""")
