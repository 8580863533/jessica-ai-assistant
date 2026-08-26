import os
import sys
import asyncio
import tempfile
import streamlit as st

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

try:
    from core.brain import generate_response
    from skills.intent_classifier import classify, should_handle_locally
except Exception as e:
    st.error(f"Error loading Gilli core modules: {e}")

import edge_tts

st.set_page_config(
    page_title="Jessica AI Assistant - Live Demo",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp { background-color: #0e1117; }
    .main-title {
        font-size: 2.6rem; font-weight: 700;
        background: linear-gradient(90deg, #4F46E5, #06B6D4);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    .sub-title { font-size: 1.1rem; color: #9CA3AF; margin-bottom: 1.5rem; }
    .feature-card {
        background-color: #1F2937; border-radius: 10px; padding: 1rem;
        border: 1px solid #374151; margin-bottom: 0.8rem;
    }
    .tag-badge {
        background-color: #312E81; color: #E0E7FF; padding: 2px 8px;
        border-radius: 4px; font-size: 0.85rem; font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

async def generate_speech_file(text: str, voice: str = "en-US-JennyNeural") -> str:
    temp_dir = tempfile.gettempdir()
    output_path = os.path.join(temp_dir, "web_gilli_speech.mp3")
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)
    return output_path

def get_audio_file(text: str) -> str:
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        path = loop.run_until_complete(generate_speech_file(text))
        loop.close()
        return path
    except Exception as e:
        print(f"TTS Error: {e}")
        return ""

with st.sidebar:
    st.image("https://img.icons8.com/isometric/96/bot.png", width=70)
    st.markdown("### **Jessica AI (Gilli)**")
    st.markdown("Smart Voice and System AI Assistant")
    st.divider()

    selected_tab = st.radio(
        "Navigation",
        ["Live AI Chat and Voice", "Local ML Intent Classifier", "Code Fixer and Debugger", "Skills and Capabilities"],
        index=0
    )

    st.divider()
    st.caption("⚙️ **Engine**: Groq Llama 3.3 70B")
    st.caption("🎙️ **Voice**: MS Edge TTS (Jenny)")
    st.caption("🤖 **Repository**: [GitHub](https://github.com/8580863533/jessica-ai-assistant)")

st.markdown('<div class="main-title">🤖 Jessica AI Assistant (Gilli)</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Interactive Live Web Demo & Voice Simulator</div>', unsafe_allow_html=True)

if not os.environ.get("GROQ_API_KEY"):
    st.warning("⚠️ GROQ_API_KEY is not set in environment settings. Please set it in Streamlit Secrets or .env file.")

if selected_tab == "Live AI Chat and Voice":
    st.subheader("💬 Chat with Gilli")
    st.write("Talk or type to test Gilli responses, system command tags, and voice synthesis live.")

    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hey boss! Good to see you. What can I do for you today?"}
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if "audio" in msg and msg["audio"]:
                st.audio(msg["audio"], format="audio/mp3")

    user_query = st.chat_input("Ask Gilli anything (e.g., open chrome, fix my code, what can you do?)...")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("💡 Hello Gilli"):
            user_query = "Hello Gilli"
    with col2:
        if st.button("🚀 Open Excel"):
            user_query = "Open Excel"
    with col3:
        if st.button("🔒 Lock Screen"):
            user_query = "Lock my computer"
    with col4:
        if st.button("🔋 Battery Check"):
            user_query = "Check system health and battery"

    if user_query:
        st.session_state.messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        with st.chat_message("assistant"):
            with st.spinner("Gilli is thinking..."):
                response_text = generate_response(user_query)
                st.markdown(response_text)

                audio_path = get_audio_file(response_text)
                if audio_path and os.path.exists(audio_path):
                    with open(audio_path, "rb") as f:
                        audio_bytes = f.read()
                    st.audio(audio_bytes, format="audio/mp3")
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response_text,
                        "audio": audio_bytes
                    })
                else:
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response_text,
                        "audio": None
                    })

elif selected_tab == "Local ML Intent Classifier":
    st.subheader("⚡ Local ML Intent Classifier (Zero API Calls)")
    st.write("Gilli uses a local scikit-learn TF-IDF + Naive Bayes model to classify simple commands in < 1 millisecond, routing them directly without calling the Groq API.")

    sample_input = st.text_input("Test a command phrase:", value="open file manager")

    if sample_input:
        intent, confidence = classify(sample_input)
        local_handled, _ = should_handle_locally(sample_input)

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.metric("Predicted Intent", intent)
        with col_b:
            st.metric("Confidence Level", f"{confidence:.0%}")
        with col_c:
            st.metric("Execution Route", "⚡ Local (Instant)" if local_handled else "🌐 Groq LLM API")

        if local_handled:
            st.success(f"✅ High confidence! '{sample_input}' would be executed instantly without sending data to the cloud.")
        else:
            st.info(f"ℹ️ Complex/conversational query. '{sample_input}' is routed to Groq Llama 3.3 70B for full context processing.")

elif selected_tab == "Code Fixer and Debugger":
    st.subheader("💻 AI Code Assistant & Debugger")
    st.write("Paste your broken code below and Gilli will debug, fix errors, and explain the solution.")

    sample_code = st.text_area(
        "Python Code Editor:",
        value="""def calculate_average(numbers):
    total = 0
    for i in range(len(numbers)):
        total += numbers[i]
    return total / len(numbers)

# Test with empty list (will cause ZeroDivisionError)
print(calculate_average([]))""",
        height=200
    )

    if st.button("🛠️ Fix Code with Gilli"):
        with st.spinner("Analyzing and fixing code..."):
            prompt = f"Fix this code and explain the fix concisely:\n`python\n{sample_code}\n`"
            response = generate_response(prompt)
            st.markdown("### Gilli Solution:")
            st.markdown(response)

elif selected_tab == "Skills and Capabilities":
    st.subheader("📋 Gilli 27 Action Skills")
    st.write("Gilli features 27 built-in action skills spanning desktop control, system management, vision, and AI memory.")

    skills_data = [
        ("📱 App Launcher", "Opens desktop apps (Chrome, Excel, Word, Notepad, VSCode, Spotify, etc.)", "[APP:app_name]"),
        ("⚡ System Controls", "Volume, Brightness, Shutdown, Restart, Cancel Shutdown", "[SHUTDOWN], [VOLUME:50]"),
        ("🔍 System Health", "RAM usage, CPU status, disk space, battery diagnostic check", "[DIAGNOSE]"),
        ("👁️ Computer Vision", "Webcam object detection & facial emotion analysis", "[SEECAM], [EMOTION]"),
        ("📜 Screen OCR", "Extracts text from focused window or PDF documents", "[OCR:screenshot], [OCR:pdf]"),
        ("🧠 Long-term Memory", "Stores and recalls personal details using ChromaDB vector database", "[MEMORIZE:], [RECALL:]"),
        ("🎨 Personalization", "Changes Windows wallpaper, dark/light theme, system accent colors", "[WALLPAPER:], [THEME:dark]"),
        ("💬 Hands-free WhatsApp", "Sends WhatsApp messages directly to contacts", "[SENDMSG:contact|text]")
    ]

    for title, desc, tag in skills_data:
        st.markdown(f"""
        <div class="feature-card">
            <h4>{title} <span class="tag-badge">{tag}</span></h4>
            <p style="color: #D1D5DB; margin-bottom: 0;">{desc}</p>
        </div>
        """, unsafe_allow_html=True)
