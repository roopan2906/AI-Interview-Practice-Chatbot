from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest
from interviewiq import db, ai


def test_interview_workflow(tmp_path, monkeypatch):
    engine = create_engine(f'sqlite:///{tmp_path / "test.db"}', connect_args={'check_same_thread': False})
    monkeypatch.setattr(db, 'engine', engine)
    monkeypatch.setattr(db, 'Session', sessionmaker(engine, expire_on_commit=False))
    monkeypatch.setattr(ai, 'question', lambda context: 'Explain a Python generator.')
    monkeypatch.setattr(ai, 'evaluate', lambda *args: ai.Evaluation(
        technical_correctness=8, relevance=8, completeness=8, clarity=8,
        logical_structure=8, practical_understanding=8, communication_quality=8,
        strengths=['Clear'], missing_points=[], mistakes=[], suggestions=[],
        improved_answer='An example', follow_up='Why?', topics=['Python']))
    app = AppTest.from_file('../app.py', default_timeout=30).run()
    app.sidebar.radio[0].set_value('AI Mock Interview').run()
    app.number_input[0].set_value(1)
    app.button[0].click().run()
    assert not app.exception
    app.text_area[0].set_value('A generator yields values lazily.')
    next(b for b in app.button if b.label == 'Evaluate answer →').click().run()
    assert not app.exception
    with db.Session() as session:
        interview = session.query(db.Interview).one()
        assert interview.status == 'completed'
        assert interview.turns[0].score == 8
        assert interview.turns[0].answer == 'A generator yields values lazily.'
