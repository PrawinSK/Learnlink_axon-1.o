import streamlit as st
from google import genai
from google.api_core import exceptions
import os
import io
import contextlib
from dotenv import load_dotenv
import streamlit.components.v1 as components
from streamlit_monaco import st_monaco

# --- 1. CONFIG & API SETUP ---
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
client = genai.Client(api_key=api_key)

st.set_page_config(page_title="Axon AI Assessment", layout="wide")

# Professional Enterprise CSS
st.markdown("""
    <style>
    .stApp { background-color: #0d1117; color: #c9d1d9; }
    .stSidebar { background-color: #161b22; border-right: 1px solid #30363d; }
    .phase-header { background: linear-gradient(90deg, #1f6feb, #238636); padding: 10px; border-radius: 8px; text-align: center; color: white; font-weight: bold; margin-bottom: 15px; }
    .output-box { background-color: #010409; border: 1px solid #30363d; padding: 10px; border-radius: 5px; font-family: 'Courier New', monospace; color: #7ee787; }
    </style>
    """, unsafe_allow_html=True)

# --- 2. REINFORCED PROCTORING ---
components.html("""
<script>
    const doc = window.parent.document;
    // Tab tracking
    doc.addEventListener("visibilitychange", () => {
        if (doc.hidden) { window.parent.alert("🚨 PROCTORING ALERT: Tab switch detected. This event is logged."); }
    });
    // Block Paste
    doc.addEventListener('paste', (e) => {
        e.preventDefault();
        window.parent.alert("🚨 MALPRACTICE: Manual typing only. Paste disabled.");
    });
    // Block Right Click
    doc.addEventListener('contextmenu', e => e.preventDefault());
</script>
""", height=0)

# --- 3. SESSION STATE ---
if "phase" not in st.session_state: st.session_state.phase = "VERIFICATION"
if "messages" not in st.session_state: st.session_state.messages = []
if "code_content" not in st.session_state: st.session_state.code_content = "# Write code here\nprint('Axon Ready')"
if "cand_data" not in st.session_state: st.session_state.cand_data = {}

# --- 4. PHASE: VERIFICATION ---
if st.session_state.phase == "VERIFICATION":
    st.title("📋 Candidate Onboarding")
    with st.form("gate"):
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Full Name")
            edu = st.text_input("University/Degree")
        with col2:
            role_input = st.text_input("Applying for Role")
            goals = st.text_input("Career Objectives")
        
        if st.form_submit_button("Start Assessment"):
            if name and role_input:
                st.session_state.cand_data = {"name": name, "edu": edu, "role": role_input, "goals": goals}
                st.session_state.phase = "ASSESSMENT"
                st.rerun()
            else:
                st.error("Name and Role are required.")
    st.stop()

# --- 5. MAIN ASSESSMENT UI ---
st.sidebar.title("🔐 Axon Portal")
ROLES_DIR = "roles"
role_files = [f for f in os.listdir(ROLES_DIR) if f.endswith(".txt")] if os.path.exists(ROLES_DIR) else []
selected_role = st.sidebar.selectbox("Interview Rubric", role_files)

if st.sidebar.button("Reset Interview"):
    st.session_state.clear()
    st.rerun()

chat_col, code_col = st.columns([1, 1.3])

with chat_col:
    st.markdown(f"<div class='phase-header'>INTERVIEW: {st.session_state.cand_data['name']}</div>", unsafe_allow_html=True)
    
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]): st.markdown(msg["content"])

    if prompt := st.chat_input("Response to Axon..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # Build Context
        role_ctx = ""
        if selected_role:
            with open(os.path.join(ROLES_DIR, selected_role), "r", encoding="utf-8") as f:
                role_ctx = f.read()

        sys_prompt = f"""You are Axon, an HR Interviewer. 
        Candidate: {st.session_state.cand_data}. 
        Rubric: {role_ctx}. 
        Current Code in Editor: {st.session_state.code_content}.
        Evaluate the code for bugs. Ask ONE adaptive question."""

        with st.spinner("Axon is thinking..."):
            try:
                # Optimized History to save tokens
                history = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.messages[-5:]])
                response = client.models.generate_content(
                    model="gemini-3-flash-preview", 
                    contents=f"{sys_prompt}\n\nHistory:\n{history}"
                )
                st.session_state.messages.append({"role": "assistant", "content": response.text})
                st.rerun()
            except Exception as e:
                st.error("⚠️ Quota Exceeded or AI Busy. Please wait a moment and try again.")

with code_col:
    st.subheader("💻 Live Code Workspace")
    
    # Stable Editor
    new_code = st_monaco(value=st.session_state.code_content, height="450px", language="python", theme="vs-dark")
    if new_code is not None:
        st.session_state.code_content = new_code

    if st.button("▶️ RUN CODE", use_container_width=True):
        st.markdown("**Console Output:**")
        output_io = io.StringIO()
        try:
            with contextlib.redirect_stdout(output_io):
                # Ensure it's a string before exec
                exec(str(st.session_state.code_content), {"__builtins__": __builtins__}, {})
            res = output_io.getvalue()
            st.markdown(f"<div class='output-box'>{res if res else 'Success (No Output)'}</div>", unsafe_allow_html=True)
        except Exception as e:
            st.error(f"Execution Error: {e}")