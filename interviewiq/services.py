import io, json, re
from datetime import datetime
import pymupdf
from docx import Document as Docx
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit

SKILLS = ['python','java','javascript','typescript','c++','sql','react','node.js','django','flask','fastapi','aws','azure','docker','kubernetes','machine learning','deep learning','pandas','tensorflow','pytorch','git','html','css','data analysis']
def extract_file(name, data, max_mb=10):
    if len(data) > max_mb * 1024 * 1024: raise ValueError('File exceeds the upload size limit.')
    if not data: raise ValueError('The file is empty.')
    try:
        if name.lower().endswith('.pdf'):
            with pymupdf.open(stream=data, filetype='pdf') as pdf: text = '\n'.join(page.get_text() for page in pdf)
        elif name.lower().endswith('.docx'):
            text = '\n'.join(p.text for p in Docx(io.BytesIO(data)).paragraphs)
        elif name.lower().endswith('.txt'): text = data.decode('utf-8')
        else: raise ValueError('Use a PDF, DOCX, or UTF-8 TXT file.')
    except ValueError: raise
    except Exception: raise ValueError('Unable to read this document. Check that it is valid and not encrypted.') from None
    if not text.strip(): raise ValueError('No text found. Scanned PDFs require OCR, which is not available.')
    return text[:50000]
def skills(text):
    return sorted(s for s in SKILLS if re.search(r'(?<![\w])' + re.escape(s) + r'(?![\w])', text.lower()))
def skill_gap(candidate, requirements):
    have, need = set(skills(candidate)), set(skills(requirements))
    return sorted(have & need), sorted(need - have), round(100 * len(need - have) / len(need), 1) if need else None

def report_data(interview):
    return {'interview': {'role': interview.role, 'category': interview.category, 'difficulty': interview.difficulty, 'status': interview.status, 'date': interview.created_at.isoformat()}, 'turns': [{'question': t.question, 'answer': t.answer, 'score': t.score, 'feedback': json.loads(t.feedback) if t.feedback else None} for t in interview.turns]}
def pdf_report(data):
    output = io.BytesIO(); c = canvas.Canvas(output); width, height = c._pagesize; y = height - 50
    lines = ['InterviewIQ — Interview report', json.dumps(data['interview'], ensure_ascii=False)]
    for i, t in enumerate(data['turns'], 1):
        lines += [f'Question {i}: {t["question"]}', f'Answer: {t["answer"]}', f'Score: {t["score"]}/10', 'Feedback: ' + json.dumps(t['feedback'], ensure_ascii=False)]
    for line in lines:
        for part in simpleSplit(line, 'Helvetica', 10, width - 90):
            if y < 50: c.showPage(); y = height - 50
            c.drawString(45, y, part); y -= 15
        y -= 8
    c.save(); return output.getvalue()
