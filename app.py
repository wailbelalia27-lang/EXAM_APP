import streamlit as st
import google.generativeai as genai
import os
import json
from PyPDF2 import PdfReader
import docx

# --- 1. إعدادات الأمان والذكاء الاصطناعي ---
genai.configure(api_key=os.environ.get("GOOGLE_API_KEY"))

# --- 2. إدارة الحالة والذاكرة (Session State) ---
if 'lang' not in st.session_state: st.session_state.lang = 'EN'
if 'files_content' not in st.session_state: st.session_state.files_content = {}
if 'exam_started' not in st.session_state: st.session_state.exam_started = False
if 'questions' not in st.session_state: st.session_state.questions = []
if 'user_name' not in st.session_state: st.session_state.user_name = "User"

# --- 3. نظام الترجمة (EN/FR) ---
texts = {
    'EN': {
        'welcome': "Welcome Dr.",
        'msq': "MSQ EXAM",
        'add': "Add File +",
        'num_q': "How many questions?",
        'type': "Question Type",
        'score_sys': "Scoring System",
        'timer': "Exam Duration",
        'start': "START",
        'result': "Show Result",
        'rank': "File Ranking (Performance)",
        'score': "Your Score"
    },
    'FR': {
        'welcome': "Bienvenue Dr.",
        'msq': "EXAMEN QCM",
        'add': "Ajouter un fichier +",
        'num_q': "Combien de questions ?",
        'type': "Type de question",
        'score_sys': "Système de notation",
        'timer': "Durée de l'examen",
        'start': "COMMENCER",
        'result': "Afficher le Résultat",
        'rank': "Classement des fichiers (Performance)",
        'score': "Votre Score"
    }
}
L = texts[st.session_state.lang]

# --- 4. معالجة الملفات (PDF/DOCX) ---
def extract_text(file):
    text = ""
    if file.name.endswith('.pdf'):
        pdf = PdfReader(file)
        for page in pdf.pages: text += page.extract_text()
    elif file.name.endswith('.docx'):
        doc = docx.Document(file)
        for para in doc.paragraphs: text += para.text
    return text

# --- 5. منطق التصحيح الرياضي ---
def grade_exam(user_answers, questions, system):
    total_score = 0
    per_file_score = {}
    for i, q in enumerate(questions):
        correct = set(q['correct'])
        user = set(user_answers.get(i, []))
        q_score = 0
        if system == "tout ou rien":
            q_score = 1.0 if user == correct else 0.0
        elif system == "partial positive":
            correct_chosen = len(user.intersection(correct))
            wrong_chosen = len(user.difference(correct))
            q_score = max(0, (correct_chosen - wrong_chosen) / len(correct))
        elif system == "partial negative":
            if user.difference(correct): q_score = 0.0
            else: q_score = len(user) / len(correct)
        total_score += q_score
        fname = q['source']
        per_file_score[fname] = per_file_score.get(fname, 0) + q_score
    return total_score, per_file_score

# --- 6. واجهة المستخدم (CSS) ---
st.markdown(f"""
    <style>
    .stApp {{ background-color: #0e1117; color: white; }}
    </style>
""", unsafe_allow_html=True)

# --- 7. بناء الهيكل الرئيسي ---
col_l1, col_l2, _ = st.columns([0.1, 0.1, 0.8])
with col_l1: 
    if st.button("EN"): st.session_state.lang = 'EN'; st.rerun()
with col_l2: 
    if st.button("FR"): st.session_state.lang = 'FR'; st.rerun()

st.title(f"{L['welcome']} {st.session_state.user_name}")

if not st.session_state.exam_started:
    uploaded = st.file_uploader(L['add'], accept_multiple_files=True)
    if uploaded:
        for f in uploaded:
            if f.name not in st.session_state.files_content:
                st.session_state.files_content[f.name] = extract_text(f)
        
        st.write(f"Memory: {len(st.session_state.files_content)} files loaded.")
        
        n_q = st.radio(L['num_q'], [20, 40, 60, 80], horizontal=True)
        q_type = st.radio(L['type'], ["QSC", "QSM", "MIX"], horizontal=True)
        s_sys = st.radio(L['score_sys'], ["partial positive", "partial negative", "tout ou rien"], horizontal=True)
        
        if st.button(L['start']):
            model = genai.GenerativeModel('gemini-1.5-flash')
            all_text = "\n".join([f"File {n}: {t[:2000]}" for n, t in st.session_state.files_content.items()])
            prompt = f"Generate {n_q} medical MCQs in {st.session_state.lang} from this text. Type: {q_type}. Return JSON: {{\"questions\": [{{\"q\": \"..\", \"options\": [\"..\"], \"correct\": [0], \"source\": \"filename\"}}]}}"
            try:
                response = model.generate_content(prompt)
                data = json.loads(response.text.strip('`json\n '))
                st.session_state.questions = data['questions']
                st.session_state.exam_started = True
                st.rerun()
            except:
                st.error("Error generating questions. Check API Key or Text.")

# --- 8. عرض الامتحان ---
else:
    user_answers = {}
    for i, q in enumerate(st.session_state.questions):
        st.subheader(f"Q{i+1}: {q['q']}")
        user_answers[i] = []
        for idx, opt in enumerate(q['options']):
            if st.checkbox(f"{chr(65+idx)}. {opt}", key=f"q{i}o{idx}"):
                user_answers[i].append(idx)
                
    if st.button(L['result']):
        score, file_ranks = grade_exam(user_answers, st.session_state.questions, "partial positive")
        final_20 = (score / len(st.session_state.questions)) * 20
        st.header(f"{L['score']}: {final_20:.2f}/20")
