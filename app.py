import streamlit as st
from google.api_core.client_options import ClientOptions
from google.cloud import documentai_v1 as documentai
from google.cloud import aiplatform
from google import genai
import json
import os
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import requests
from dotenv import load_dotenv
load_dotenv() 

# ---- Custom CSS for UI polish ----
st.set_page_config(page_title="Contract Analyzer", layout="wide")
if 'analysis_results' not in st.session_state:
    st.session_state['analysis_results'] = {}

st.markdown("""
    <style>
    .main {
        background-color: #f7f9fa;
        color: #333;
    }
    .stButton>button {
        color: white;
        background-color: #007bff;
        border: none;
        border-radius: 8px;
        padding: 0.5em 2em;
        font-weight: bold;
        transition: background-color 0.2s;
    }
    .stButton>button:hover {
        background-color: #0056b3;
    }
    .stFileUploader label {
        font-weight: bold;
        color: #007bff;
    }
    .stExpander {
        border-radius: 10px;
        border: 1px solid #e0e0e0;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        padding: 1rem;
        margin-top: 1rem;
    }
    .stExpanderHeader {
        font-size: 1.1em;
        color: #007bff;
        font-weight: bold;
    }
    .header-box {
        background: linear-gradient(90deg, #007bff 0%, #00b8a9 100%);
        padding: 2em;
        border-radius: 15px;
        color: white;
        text-shadow: 1px 1px 2px rgba(0,0,0,0.2);
        margin-bottom: 2em;
    }
    .st-d-block h4 {
        color: #007bff;
        border-bottom: 2px solid #e0e0e0;
        padding-bottom: 0.5rem;
    }
    .stInfo {
        border-radius: 8px;
        border-left: 5px solid #007bff;
    }
    </style>
""", unsafe_allow_html=True)

# --- MULTI-LANGUAGE FEATURE ---
LANGUAGES = {
    "English": "en",
    "Hindi": "hi",
    "Telugu": "te",
    "Kannada": "kn",
    "Bengali": "bn",
    "Marathi": "mr",
    "Tamil": "ta",
    "Urdu": "ur"
}

def translate_text(text, target_lang):
    if target_lang == "en":
        return text
    url = "https://translate.googleapis.com/translate_a/single"
    params = {
        "client": "gtx",
        "sl": "en",
        "tl": target_lang,
        "dt": "t",
        "q": text
    }
    try:
        response = requests.get(url, params=params)
        if response.status_code == 200:
            result = response.json()
            return "".join([t[0] for t in result[0]])
        else:
            return text
    except Exception:
        return text

if 'selected_language' not in st.session_state:
    st.session_state['selected_language'] = "English"

st.sidebar.markdown("🌐 *Select Language*")
selected_language = st.sidebar.selectbox(
    "Choose your language",
    list(LANGUAGES.keys()),
    index=list(LANGUAGES.keys()).index(st.session_state['selected_language'])
)
st.session_state['selected_language'] = selected_language
TARGET_LANG = LANGUAGES[selected_language]

def _(text):
    return translate_text(text, TARGET_LANG)

st.markdown(f"""
    <div class="header-box">
        <h1 style="color:white; text-align:center;">🤖 { _('Contract Analyzer: Demystify Legal Documents') }</h1>
        <p style="text-align:center;">{ _("Welcome! This tool uses Google Cloud's Generative AI to help you understand complex legal documents.") }</p>
        <p style="text-align:center;"><b>- { _('Upload') }</b> { _('a contract PDF (rental, loan, service, etc.).') }</p>
        <p style="text-align:center;"><b>- { _('Get clear summaries, plain-English explanations, and answers to your questions.') }</b></p>
        <p style="text-align:center;"><b>- { _('Your document is processed securely and privately.') }</b></p>
    </div>
""", unsafe_allow_html=True)

st.info(_("Disclaimer: This tool provides AI-generated explanations for informational purposes only and is not a substitute for professional legal advice."))

# ---------------------------
# CONFIG & AUTHENTICATION
# ---------------------------
PROJECT_ID = os.getenv("PROJECT_ID")
LOCATION = os.getenv("LOCATION", "us")
PROCESSOR_ID = os.getenv("PROCESSOR_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY)

# Set Google credentials path (add this before using Document AI)
GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = GOOGLE_CREDENTIALS_PATH

# ---------------------------
# DOCUMENT UPLOADER & PROCESSING
# ---------------------------
st.markdown(_("#### 📄 Upload your contract PDF"))
uploaded_file = st.file_uploader(
    "",
    type="pdf",
    help=_("Your file is processed securely and not stored.")
)

if uploaded_file:
    file_content = uploaded_file.read()

    # Document AI extraction
    with st.spinner("🔍 Extracting text from your contract..."):
        try:
            opts = ClientOptions(api_endpoint=f"{LOCATION}-documentai.googleapis.com")
            docai_client = documentai.DocumentProcessorServiceClient(client_options=opts)
            name = docai_client.processor_path(PROJECT_ID, LOCATION, PROCESSOR_ID)
            document = documentai.RawDocument(content=file_content, mime_type="application/pdf")
            request = documentai.ProcessRequest(name=name, raw_document=document)
            result = docai_client.process_document(request=request)
            extracted_text = result.document.text
            st.session_state['extracted_text'] = extracted_text
        except Exception as e:
            st.error(f"❌ Failed to extract text from PDF: {e}")
            st.stop()

    def translate_output(text):
        # Translate only if not English and text is not empty
        if TARGET_LANG != "en" and text and isinstance(text, str):
            return translate_text(text, TARGET_LANG)
        return text

    st.subheader(_("📝 Extracted Text Preview"))
    with st.expander(_("Show full extracted text")):
        st.code(translate_output(extracted_text), language="markdown")

    st.markdown("---")
    st.subheader(_("✨ Get your analysis!"))
    
    # Organize features into columns for a cleaner layout
    col1, col2 = st.columns(2)

    with col1:
        # FEATURE 1: Clause Simplification + Summary
        st.markdown(_("#### 1️⃣ Clause Simplification & Summary"))
        st.caption(_("Breaks down complex clauses and summarizes key points."))
        if st.button(_("Analyze Clauses & Summary"), key="btn1"):
            with st.spinner(_("Generating clause breakdown and summary...")):
                prompt1 = f"""
                You are a legal assistant AI.
                You MUST return a valid JSON object with TWO keys only: "clauses" and "summary". 
                Do not skip either one.

                1. "clauses": an array of objects. Each object must contain:
                    - clause_number (int, sequential)
                    - original_clause (verbatim text of that clause)
                    - simplified_clause (plain-English rewrite)

                2. "summary": a single object with the following keys:
                    - parties
                    - effective_dates
                    - payment_terms
                    - termination_conditions
                    - risks_obligations
                    - plain_english_summary (array of 5 simple bullet points)

                Make sure your JSON is well-formed and includes both sections.

                Contract text:
                {extracted_text}
                """
                resp1 = client.models.generate_content(model="gemini-1.5-flash", contents=prompt1)
            with st.expander(_("Show Clauses & Summary"), expanded=True):
                try:
                    out1 = json.loads(resp1.text)
                    # Translate all string values in the output
                    def translate_json(obj):
                        if isinstance(obj, dict):
                            return {k: translate_json(v) for k, v in obj.items()}
                        elif isinstance(obj, list):
                            return [translate_json(i) for i in obj]
                        elif isinstance(obj, str):
                            return translate_output(obj)
                        else:
                            return obj
                    out1_translated = translate_json(out1)
                    st.session_state['analysis_results']['clauses_summary'] = out1_translated
                    st.json(out1_translated)
                except Exception:
                    st.session_state['analysis_results']['clauses_summary'] = translate_output(resp1.text)
                    st.write(translate_output(resp1.text))

        # FEATURE 3: Multi-Contract Splitter
        st.markdown(_("#### 3️⃣ Multi-Contract Splitter"))
        st.caption(_("Detects and separates multiple contracts in one document."))
        if st.button(_("Check for Multiple Contracts"), key="btn3"):
            with st.spinner(_("Checking for multiple contracts...")):
                prompt3 = f"""
                The input may contain multiple contracts or agreements inside one document.
                Split them into separate JSON objects. Each object must have:
                - contract_number
                - title
                - start_page, end_page
                - main_subject

                If there's only one contract, return an array with one item.

                Contract:
                {extracted_text}
                """
                resp3 = client.models.generate_content(model="gemini-1.5-flash", contents=prompt3)
            with st.expander(_("Show Contract Splitter Output"), expanded=True):
                try:
                    out3 = json.loads(resp3.text)
                    out3_translated = translate_json(out3)
                    st.session_state['analysis_results']['multi_contract'] = out3_translated
                    st.json(out3_translated)
                except Exception:
                    st.session_state['analysis_results']['multi_contract'] = translate_output(resp3.text)
                    st.write(translate_output(resp3.text))

        # FEATURE 5: Risk & Red Flag Detector
        st.markdown(_("#### 5️⃣ Risk & Red Flag Detector"))
        st.caption(_("Highlights risky, unusual, or one-sided clauses."))
        if st.button(_("Detect Risks"), key="btn5"):
            with st.spinner(_("Detecting risks and red flags...")):
                prompt5 = f"""
                Identify any risky, unusual, or one-sided clauses in this contract. 
                For each, return:
                - clause_number
                - original_text
                - risk_reason (plain English)
                - suggested_action (what the user should ask or negotiate)
                Return as a JSON array.
                Contract:
                {extracted_text}
                """
                resp5 = client.models.generate_content(model="gemini-1.5-flash", contents=prompt5)
            with st.expander(_("Show Risks & Red Flags"), expanded=True):
                try:
                    out5 = json.loads(resp5.text)
                    out5_translated = translate_json(out5)
                    st.session_state['analysis_results']['risks'] = out5_translated
                    st.json(out5_translated)
                except Exception:
                    st.session_state['analysis_results']['risks'] = translate_output(resp5.text)
                    st.write(translate_output(resp5.text))

    with col2:
        # FEATURE 2: Key Facts Extractor
        st.markdown(_("#### 2️⃣ Key Facts Extractor"))
        st.caption(_("Extracts parties, law, money, obligations, and signature requirements."))
        if st.button(_("Extract Key Facts"), key="btn2"):
            with st.spinner(_("Extracting key facts...")):
                prompt2 = f"""
                Extract structured information from the contract.
                Return JSON with fields:
                - parties (array of names/companies involved)
                - governing_law (jurisdiction)
                - monetary_amounts (array of {{"amount":value, "context":reason}})
                - obligations (array of main duties/obligations)
                - signatures_required (yes/no)

                Contract:
                {extracted_text}
                """
                resp2 = client.models.generate_content(model="gemini-1.5-flash", contents=prompt2)
            with st.expander(_("Show Key Facts"), expanded=True):
                try:
                    out2 = json.loads(resp2.text)
                    out2_translated = translate_json(out2)
                    st.session_state['analysis_results']['key_facts'] = out2_translated
                    st.json(out2_translated)
                except Exception:
                    st.session_state['analysis_results']['key_facts'] = translate_output(resp2.text)
                    st.write(translate_output(resp2.text))

        # FEATURE 4: Multi-level Summarizer
        st.markdown(_("#### 4️⃣ Multi-level Summarizer"))
        st.caption(_("Get a short, detailed, and bullet-point summary."))
        if st.button(_("Generate Summaries"), key="btn4"):
            with st.spinner(_("Summarizing contract...")):
                prompt4 = f"""
                Summarize this contract at 3 levels:
                - short_summary (max 3 lines, plain English)
                - detailed_summary (1 paragraph)
                - bullet_summary (5 concise bullet points)

                Contract:
                {extracted_text}
                """
                resp4 = client.models.generate_content(model="gemini-1.5-flash", contents=prompt4)
            with st.expander(_("Show Summaries"), expanded=True):
                try:
                    out4 = json.loads(resp4.text)
                    out4_translated = translate_json(out4)
                    st.session_state['analysis_results']['summaries'] = out4_translated
                    st.json(out4_translated)
                except Exception:
                    st.session_state['analysis_results']['summaries'] = translate_output(resp4.text)
                    st.write(translate_output(resp4.text))

        # FEATURE 6: Jargon Buster
        st.markdown(_("#### 6️⃣ Jargon Buster: Legal Terms Explained"))
        st.caption(_("Automatically detects and explains legal jargon."))
        if st.button(_("Explain Legal Jargon"), key="btn6"):
            with st.spinner(_("Explaining legal jargon...")):
                prompt6 = f"""
                Identify all legal terms and jargon in the following contract. For each term, provide:
                - term (the word or phrase)
                - definition (simple, plain-English explanation)
                - example_usage (how it appears in the contract, or a sample sentence)

                Return as a JSON array.

                Contract:
                {extracted_text}
                """
                resp6 = client.models.generate_content(model="gemini-1.5-flash", contents=prompt6)
            with st.expander(_("Show Legal Jargon Explanations"), expanded=True):
                try:
                    out6 = json.loads(resp6.text)
                    out6_translated = translate_json(out6)
                    st.session_state['analysis_results']['jargon'] = out6_translated
                    st.json(out6_translated)
                except Exception:
                    st.session_state['analysis_results']['jargon'] = translate_output(resp6.text)
                    st.write(translate_output(resp6.text))

    st.markdown("---")

    # FEATURE 7: Retrieval-Augmented Generation (RAG) Q&A
    st.markdown(_("#### 7️⃣ Retrieval-Augmented Q&A (RAG)"))
    st.caption(_("Get answers grounded in the contract text, not general knowledge."))

    def retrieve_context(query_text, source_text, top_k=3):
        chunks = [chunk.strip() for chunk in source_text.split('.') if len(chunk.strip()) > 50]
        results = [chunk for chunk in chunks if any(word in chunk.lower() for word in query_text.lower().split())]
        return results[:top_k]

    st.subheader(_("💬 Ask a Question About Your Contract"))
    st.caption(_("Type your question below to get a plain-English answer."))
    user_question = st.text_input(_("Type your question here:"), key="qa_q")

    if user_question and extracted_text:
        with st.spinner(_("Generating answer...")):
            retrieved_contexts = retrieve_context(user_question, extracted_text)
            context_str = "\n".join(retrieved_contexts)
            qa_prompt = f"""
            You are a legal assistant AI. Based only on the following contract excerpts, answer the user's question in plain English.
            If the answer cannot be found in the excerpts, state that clearly.

            Contract Excerpts:
            {context_str}

            Question:
            {user_question}
            """
            qa_resp = client.models.generate_content(model="gemini-1.5-flash", contents=qa_prompt)
        st.success(translate_output(qa_resp.text))
        st.session_state['analysis_results']['qa'] = {
            "question": user_question,
            "answer": translate_output(qa_resp.text)
        }

    st.markdown("---")
    st.markdown("### 📄 Download Your Analysis as PDF")

    def generate_pdf(analysis_results):
        buffer = BytesIO()
        c = canvas.Canvas(buffer, pagesize=letter)
        width, height = letter
        y = height - 40

        c.setFont("Helvetica-Bold", 16)
        c.drawString(40, y, "Contract Analyzer Report")
        y -= 30

        for section, content in analysis_results.items():
            c.setFont("Helvetica-Bold", 13)
            c.drawString(40, y, section.replace("_", " ").title())
            y -= 18
            c.setFont("Helvetica", 10)
            if isinstance(content, dict) or isinstance(content, list):
                content_str = json.dumps(content, indent=2, ensure_ascii=False)
            else:
                content_str = str(content)
            for line in content_str.split('\n'):
                if y < 60:
                    c.showPage()
                    y = height - 40
                c.drawString(50, y, line[:1000])
                y -= 13
            y -= 10

        c.save()
        buffer.seek(0)
        return buffer

    if st.button("Generate PDF Report"):
        with st.spinner("Generating PDF..."):
            pdf_buffer = generate_pdf(st.session_state['analysis_results'])
            st.success("PDF generated! Click below to download.")
            st.download_button(
                label="📥 Download Analysis PDF",
                data=pdf_buffer,
                file_name="contract_analysis_report.pdf",
                mime="application/pdf"
            )

else:
    st.info("Please upload a contract PDF to analyze.")