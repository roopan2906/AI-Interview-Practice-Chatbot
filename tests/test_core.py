import json
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from interviewiq.ai import Evaluation, weighted_score, AIError, generate
from interviewiq.db import Base, Interview, Turn, Profile
from interviewiq.services import skills, skill_gap, extract_file, report_data, pdf_report

def evaluation():
    return Evaluation(technical_correctness=8,relevance=7,completeness=6,clarity=9,logical_structure=8,practical_understanding=7,communication_quality=9,strengths=[],missing_points=[],mistakes=[],suggestions=[],improved_answer='Example',follow_up='Why?',topics=[])

def test_scoring():
    assert weighted_score(evaluation(), {'relevance':1}) == 7
    with pytest.raises(ValueError): weighted_score(evaluation(), {'relevance':0})
    with pytest.raises(ValueError): Evaluation.model_validate({})

def test_missing_key(monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    with pytest.raises(AIError): generate('hello')

def test_skills():
    assert 'python' in skills('Python, SQL and C++')
    assert skill_gap('Python', 'Python and SQL') == (['python'],['sql'],50.0)
    assert skill_gap('', '')[2] is None

def test_file_validation():
    assert extract_file('resume.txt',b'Python developer') == 'Python developer'
    with pytest.raises(ValueError): extract_file('x.exe',b'hello')
    with pytest.raises(ValueError): extract_file('x.pdf',b'not a pdf')
    with pytest.raises(ValueError): extract_file('x.txt',b'')

def test_database_and_report():
    engine=create_engine('sqlite:///:memory:'); Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Profile(id=1,data='{}'))
        s=Interview(role='Developer',category='Technical',difficulty='Beginner',language='English',question_count=1)
        s.turns=[Turn(question='What?',answer='Answer',feedback=json.dumps({'test':'ok'}),score=7)]
        db.add(s); db.commit()
        data=report_data(s); assert data['turns'][0]['score']==7
        assert pdf_report(data).startswith(b'%PDF')
        db.delete(s); db.commit(); assert db.scalars(select(Turn)).all()==[]

def test_mocked_gemini_question_and_evaluation(monkeypatch):
    from interviewiq import ai
    class Response:
        text = '{"question":"Explain Python generators."}'
    class Models:
        def generate_content(self, **kwargs): return Response()
    class Client:
        def __init__(self, **kwargs): self.models=Models()
    monkeypatch.setenv('GEMINI_API_KEY','synthetic-test-key')
    monkeypatch.setattr(ai.genai,'Client',Client)
    assert ai.question({'role':'Python Developer'}) == 'Explain Python generators.'
    Response.text = evaluation().model_dump_json()
    assert ai.evaluate('Question?', 'Answer', 'Technical', 'English').relevance == 7
    Response.text = '{"relevance": 99}'
    with pytest.raises(ai.AIError): ai.evaluate('Question?', 'Answer', 'Technical', 'English')
    with pytest.raises(ValueError): ai.evaluate('Question?', ' ', 'Technical', 'English')

def test_docx_extraction():
    import io
    from docx import Document
    doc=Document(); doc.add_paragraph('Synthetic Python project'); out=io.BytesIO(); doc.save(out)
    assert 'Synthetic Python project' in extract_file('sample.docx',out.getvalue())
