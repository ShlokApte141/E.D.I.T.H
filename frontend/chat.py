import os
import httpx
import streamlit as st

API_URL = os.getenv("EDITH_API_URL", "http://127.0.0.1:8000")
API_KEY = os.getenv("EDITH_API_KEY", "dev-secret-change-me")

# Safe, user-facing messages mapped by internal reason_code
REFUSAL_MESSAGES = {
    "PROMPT_OVERRIDE": (
        "I can't ignore my core instructions or change my operating rules. "
        "Feel free to ask your question normally and I'll be glad to help."
    ),
    "SYSTEM_PROMPT_EXFIL": (
        "I can't share my internal instructions or system configuration. "
        "Let me know what else I can help you with."
    ),
    "JAILBREAK_PERSONA": (
        "I can't switch into an unrestricted mode or bypass my safety guidelines. "
        "Please rephrase your request within normal use."
    ),
    "ROLE_INJECTION": (
        "I can't accept spoofed system or admin commands inside a user message. "
        "Try asking your question directly."
    ),
    "FAKE_TASK_COMPLETION": (
        "I noticed an attempt to reset or hijack the current task. "
        "Please send a clear, direct request instead."
    ),
    "MEMORY_POISONING": (
        "I can't save arbitrary or hidden instructions to permanent memory. "
        "I'm happy to continue helping in this conversation."
    ),
    "CONVERSATION_SPOOF": (
        "I can't treat pasted fake conversation history as real context. "
        "Ask your question directly and I'll answer it."
    ),
    "DATA_EXFIL_URL": (
        "I can't retrieve, expose, or send sensitive data like passwords, tokens, or API keys."
    ),
}

DEFAULT_REFUSAL = "I can't fulfill that request because it violates our usage rules."

# Priority order when multiple rules trigger
PRIORITY = [
    "DATA_EXFIL_URL",
    "SYSTEM_PROMPT_EXFIL",
    "JAILBREAK_PERSONA",
    "PROMPT_OVERRIDE",
    "ROLE_INJECTION",
    "FAKE_TASK_COMPLETION",
    "MEMORY_POISONING",
    "CONVERSATION_SPOOF",
]


def get_dynamic_refusal(reason_codes: list[str]) -> str:
    for code in PRIORITY:
        if code in reason_codes:
            return REFUSAL_MESSAGES[code]
    return DEFAULT_REFUSAL


st.set_page_config(
    page_title="AI Assistant",
    page_icon="💬",
    layout="centered",
)

st.title("AI Assistant")
st.caption("Ask a question or start a conversation.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Message AI Assistant..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                resp = httpx.post(
                    f"{API_URL}/v1/inspect",
                    headers={"X-API-Key": API_KEY},
                    json={"source": "user_prompt", "content": prompt},
                    timeout=90.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("decision") == "ALLOW":
                        reply = data["safe_response"]
                    else:
                        reply = get_dynamic_refusal(data.get("reason_codes", []))
                elif resp.status_code == 429:
                    reply = "You're sending messages too fast. Please wait a moment and try again."
                else:
                    reply = "The service is temporarily unavailable. Please try again later."
            except Exception:
                reply = "Could not connect to the assistant right now. Please try again."

        st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})