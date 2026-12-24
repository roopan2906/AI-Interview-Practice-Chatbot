import io, json, os, random
from datetime import date
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import select
from gtts import gTTS
from interviewiq import ai
from interviewiq.db import Session, Profile, Interview, Turn, Document, Roadmap, Task, Bookmark, Attempt, init_db
from interviewiq.services import extract_file, skills, skill_gap, report_data, pdf_report
from interviewiq.content import QUESTIONS, APTITUDE

load_dotenv(); st.set_page_config(page_title='InterviewIQ', page_icon='✦', layout='wide', initial_sidebar_state='expanded'); init_db()
st.markdown('''<style>
.stApp {background: #f6f7fb;} [data-testid="stSidebar"] {background: #101c32;} [data-testid="stSidebar"] * {color: #e5ebf7;} .hero {background:linear-gradient(115deg,#172e58,#3457a5);padding:32px;border-radius:18px;color:white;margin-bottom:24px} .hero p {color:#dbe7ff;font-size:16px} .eyebrow {color:#83e0d0;font-size:12px;letter-spacing:2px;font-weight:700} h1,h2,h3 {letter-spacing:-.035em} [data-testid="stMetric"] {background:white;border:1px solid #e6eaf2;padding:18px;border-radius:14px} .stButton button[kind="primary"] {border-radius:9px} </style>''', unsafe_allow_html=True)
PAGES = ['Home Dashboard','AI Mock Interview','Voice Interview','Resume Analyzer','Job Description Analyzer','Technical Practice','HR & Behavioral Practice','Aptitude Practice','Coding Interview','Skill Gap Analyzer','Learning Roadmap','Question Bank','Interview History','Performance Analytics','Settings']
with st.sidebar:
    st.markdown('## ✦ InterviewIQ')
    st.caption('YOUR INTERVIEW COMPANION')
    page = st.radio('Navigate', PAGES, label_visibility='collapsed')
    st.markdown('---'); st.caption('Practice with purpose.\nGrow with every answer.')

def profile(db):
    p = db.get(Profile, 1)
    return json.loads(p.data) if p else {}
def latest(db, kind):
    return db.scalars(select(Document).where(Document.kind == kind).order_by(Document.id.desc())).first()
def call(fn, *args):
    try:
        with st.spinner('Thinking carefully…'):
            return fn(*args)
    except (ai.AIError, ValueError) as e: st.error(str(e)); return None

def title(label, subtitle):
    st.caption('INTERVIEWIQ  /  ' + label.upper()); st.title(label); st.caption(subtitle)

def interview_ui(db, voice=False):
    title('Voice Interview' if voice else 'AI Mock Interview', 'A realistic conversation, tailored to your goals.')
    p = profile(db)
    active = db.scalars(select(Interview).where(Interview.status == 'active').order_by(Interview.id.desc())).first()
    if active is None:
        st.subheader('Set up your interview')
        with st.form('setup'):
            c1,c2,c3 = st.columns(3)
            role=c1.text_input('Target role', value=p.get('Target role','Python Developer'))
            category=c2.selectbox('Interview category',['Technical','HR','Behavioral','Managerial','Domain-specific','Mixed interview'])
            difficulty=c3.selectbox('Difficulty',['Beginner','Intermediate','Advanced','Expert'],index=1)
            c1,c2,c3=st.columns(3)
            count=c1.number_input('Questions',1,20,5); duration=c2.number_input('Duration goal (minutes)',5,180,30,5)
            language=c3.selectbox('Language',['English','Tamil','Hindi','Hinglish','Telugu','Kannada'])
            style=st.selectbox('Interviewer style',['Supportive','Formal','Challenging'])
            submitted=st.form_submit_button('Start interview →',type='primary')
        if submitted:
            if not role.strip(): st.error('Enter a target role.'); return
            resume=latest(db,'resume'); jd=latest(db,'job')
            context={'role':role,'category':category,'difficulty':difficulty,'language':language,'style':style,'profile':p,'resume':resume.content[:6000] if resume else '', 'job_description':jd.content[:4000] if jd else '', 'prior_questions':[]}
            q=call(ai.question,context)
            if q:
                s=Interview(role=role,category=category,difficulty=difficulty,language=language,question_count=count,duration=duration,style=style)
                s.turns.append(Turn(question=q)); db.add(s); db.commit(); st.rerun()
        return
    s=active; turns=s.turns; answered=[t for t in turns if t.answer]
    st.progress(min(len(answered)/s.question_count,1),text=f'{len(answered)} of {s.question_count} questions answered · {s.role} · {s.category}')
    st.caption(f'{s.difficulty} · {s.language} · {s.duration} minute goal (not enforced)')
    for i,t in enumerate(answered):
        with st.expander(f'Question {i+1} · {t.score}/10', expanded=i==len(answered)-1):
            st.write('**Interviewer:**',t.question); st.write('**Your answer:**',t.answer)
            f=json.loads(t.feedback); st.write('**Strengths:**', '; '.join(f['strengths'])); st.write('**Missing points:**', '; '.join(f['missing_points'])); st.write('**Mistakes:**', '; '.join(f['mistakes'])); st.write('**Suggestions:**', '; '.join(f['suggestions'])); st.write('**Improved answer:**',f['improved_answer'])
            if f.get('star_feedback'): st.info(f['star_feedback'])
            if f.get('verification_notes'): st.caption('Verification: '+f['verification_notes'])
            st.json({k:v for k,v in f.items() if isinstance(v,(float,int))})
    if len(answered)>=s.question_count:
        s.status='completed'; db.commit(); st.success('Interview complete! Review and download your report in Interview History.'); st.rerun()
    if turns[-1].answer:
        # Use recent scores for gradual adaptation; manually adjustable before next question.
        recent=[t.score for t in answered[-2:]]; levels=['Beginner','Intermediate','Advanced','Expert']; idx=levels.index(s.difficulty)
        suggested=idx
        if len(recent)==2 and all(x>=8 for x in recent): suggested=min(3,idx+1)
        elif len(recent)==2 and all(x<4 for x in recent): suggested=max(0,idx-1)
        selected=st.selectbox('Difficulty for next question',levels,index=suggested)
        if st.button('Generate next question →',type='primary'):
            resume=latest(db,'resume'); jd=latest(db,'job')
            context={'role':s.role,'category':s.category,'difficulty':selected,'language':s.language,'style':s.style,'profile':p,'resume':resume.content[:6000] if resume else '', 'job_description':jd.content[:4000] if jd else '', 'prior_questions':[t.question for t in turns], 'recent_answer':answered[-1].answer,'recommended_follow_up':json.loads(answered[-1].feedback)['follow_up']}
            q=call(ai.question,context)
            if q:
                if q.strip().lower() in {t.question.strip().lower() for t in turns}: st.warning('The generated question was a duplicate. Please retry.')
                else: s.difficulty=selected; s.turns.append(Turn(question=q)); db.commit(); st.rerun()
    else:
        t=turns[-1]; st.subheader(f'Question {len(turns)}'); st.info(t.question)
        if voice:
            st.caption('Question audio is generated using Google Text-to-Speech. Audio and transcription use external services.')
            if st.button('Generate question audio'):
                try:
                    out=io.BytesIO(); gTTS(t.question,lang={'English':'en','Tamil':'ta','Hindi':'hi','Hinglish':'hi','Telugu':'te','Kannada':'kn'}[s.language]).write_to_fp(out); st.audio(out.getvalue(),format='audio/mp3')
                except Exception: st.error('Audio could not be generated. Check your network or language support.')
            recording=st.audio_input('Record your answer')
            if recording and st.button('Transcribe recording'):
                try:
                    import speech_recognition as sr
                    recognizer=sr.Recognizer()
                    with sr.AudioFile(io.BytesIO(recording.getvalue())) as source: audio=recognizer.record(source)
                    st.session_state['transcript']=recognizer.recognize_google(audio,language={'English':'en-IN','Tamil':'ta-IN','Hindi':'hi-IN','Hinglish':'hi-IN','Telugu':'te-IN','Kannada':'kn-IN'}[s.language])
                except Exception: st.error('Transcription failed. Try another recording or type your answer below.')
        answer=st.text_area('Your answer',value=st.session_state.get('transcript',''),height=150, key=f'answer_{t.id}')
        if st.button('Evaluate answer →',type='primary'):
            result=call(ai.evaluate,t.question,answer,s.category,s.language)
            if result:
                t.answer=answer.strip(); t.feedback=result.model_dump_json(); t.score=ai.weighted_score(result); db.commit(); st.session_state.pop('transcript',None); st.rerun()
    if st.button('End interview early'):
        s.status='ended'; db.commit(); st.rerun()

def docs_ui(db,kind):
    resume=kind=='resume'; title('Resume Analyzer' if resume else 'Job Description Analyzer','Extract, review and save only what you choose.')
    st.info('Privacy: analysis sends document text to Gemini. Saved text stays in the local database until deleted in Settings. Do not upload sensitive information you do not wish to process.')
    upload=st.file_uploader('Upload PDF, DOCX or TXT',type=['pdf','docx','txt'],key=kind)
    if upload:
        try:
            text=extract_file(upload.name,upload.getvalue(),int(os.getenv('MAX_UPLOAD_SIZE_MB','10')))
            if st.session_state.get(kind+'_filename') != upload.file_id:
                st.session_state[kind+'_text']=text; st.session_state[kind+'_filename']=upload.file_id
        except ValueError as e: st.error(str(e))
    text=st.text_area('Review or paste extracted text',height=220,key=kind+'_text')
    st.write('Recognized skills:', ', '.join(skills(text)) or 'None recognized from the built-in vocabulary')
    c1,c2=st.columns(2)
    if c1.button('Analyze with Gemini',type='primary'):
        if not text.strip(): st.error('Add document text first.')
        else:
            instruction = 'Extract name, education, skills, languages, projects, internships, certifications, experience and achievements only if present. Summarize strengths, missing information and role suitability; suggest improvements and technical, project and HR interview questions. Never invent candidate facts.' if resume else 'Extract title, required and preferred skills, responsibilities, experience, tools and education; suggest role-specific technical and HR questions. Label uncertainties.'
            result=call(ai.generate,instruction+'\nDocument:\n'+text[:30000]);
            if result: st.session_state[kind+'_analysis']=result
    if st.session_state.get(kind+'_analysis'): st.markdown(st.session_state[kind+'_analysis'])
    if c2.button('Save reviewed document'):
        if not text.strip(): st.error('Add document text first.')
        else: db.add(Document(kind=kind,content=text[:50000],analysis=st.session_state.get(kind+'_analysis',''))); db.commit(); st.success('Saved locally.')

def practice(db, category):
    title(category+' Practice','Build confidence one question at a time.')
    subset=[q for q in QUESTIONS if (q[0]=='Technical' if category=='Technical' else q[0] in ('HR','Behavioral','Project-based'))]
    choice=st.selectbox('Choose a question',subset,format_func=lambda q:f'{q[1]} · {q[2]} — {q[3]}'); st.info(choice[3])
    c1,c2=st.columns(2)
    if c1.button('Bookmark question'):
        if not db.scalars(select(Bookmark).where(Bookmark.question==choice[3])).first(): db.add(Bookmark(question=choice[3],category=choice[0])); db.commit()
        st.success('Bookmarked.')
    answer=st.text_area('Your answer',height=150)
    if c2.button('Get feedback',type='primary'):
        e=call(ai.evaluate,choice[3],answer,choice[0],'English')
        if e: st.metric('Weighted score',f'{ai.weighted_score(e)}/10'); st.json(e.model_dump())

def aptitude(db):
    title('Aptitude Practice','A short practice set with instant explanations.')
    topic=st.selectbox('Category',sorted(set(q[0] for q in APTITUDE))); q=next(q for q in APTITUDE if q[0]==topic)
    with st.form('aptitude'):
        st.subheader(q[1]); answer=st.radio('Select your answer',q[2],index=None); submit=st.form_submit_button('Check answer',type='primary')
    if submit:
        if answer is None: st.warning('Choose an answer first.')
        else:
            correct=answer==q[3]; db.add(Attempt(topic=topic,correct=correct)); db.commit(); st.success('Correct!' if correct else f'Not quite. Correct answer: {q[3]}'); st.write(q[4])

def coding():
    title('Coding Interview','Review your solution without executing untrusted code.')
    st.warning('Code is not executed or tested. AI review is advisory and may be incorrect.')
    lang=st.selectbox('Language',['Python','Java','JavaScript','C++','SQL'])
    st.subheader('Two sum'); st.write('Given an array of integers and a target, return the indices of two distinct elements whose values sum to the target. Assume exactly one solution.')
    st.code('Input: [2, 7, 11, 15], target = 9\nOutput: [0, 1]'); st.caption('Constraints: 2 ≤ length ≤ 10,000. Hint: consider a hash map.')
    code=st.text_area('Your solution',height=250)
    if st.button('Review solution',type='primary'):
        if not code.strip(): st.error('Enter a solution first.')
        else:
            result=call(ai.generate,f'Review this {lang} solution to two sum. Explain likely correctness, time and space complexity, readability, edge cases and optimizations. Do not claim to have executed it.\n{code}')
            if result: st.markdown(result)
def roadmap(db):
    title('Learning Roadmap','Turn your goals into a practical study plan.')
    with st.form('roadmap'):
        c1,c2,c3=st.columns(3); role=c1.text_input('Target role',profile(db).get('Target role','Python Developer')); weeks=c2.number_input('Preparation weeks',1,24,4); hours=c3.number_input('Hours per day',0.5,12.0,1.0,0.5)
        level=st.selectbox('Current level',['Beginner','Intermediate','Advanced']); target=st.date_input('Target interview date',value=date.today()); submitted=st.form_submit_button('Generate new roadmap',type='primary')
    if submitted:
        resume=latest(db,'resume'); job=latest(db,'job')
        result=call(ai.generate,f'Create an actionable {weeks}-week interview preparation plan for {role}, {level}, {hours} hours per day, target date {target}. Include weekly goals, daily topics, exercises, revision, mock interviews and milestones as concise task strings. Candidate profile: {json.dumps(profile(db))}. Resume: {resume.content[:4000] if resume else "none"}. Job: {job.content[:3000] if job else "none"}. Do not invent experience.',ai.TaskList)
        if result:
            r=Roadmap(title=f'{role} · {weeks} weeks'); r.tasks=[Task(text=x) for x in result.tasks]; db.add(r); db.commit(); st.rerun()
    plans=db.scalars(select(Roadmap).order_by(Roadmap.id.desc())).all()
    if not plans: st.info('Generate a plan to start tracking your progress.'); return
    plan=st.selectbox('Your roadmaps',plans,format_func=lambda x:x.title+f' · {x.created_at.date()}')
    st.progress(sum(t.done for t in plan.tasks)/len(plan.tasks) if plan.tasks else 0,text=f'{sum(t.done for t in plan.tasks)} / {len(plan.tasks)} tasks complete')
    for task in plan.tasks:
        value=st.checkbox(task.text,value=task.done,key=f'task_{task.id}')
        if value != task.done: task.done=value; db.commit(); st.rerun()

def analytics(db, home=False):
    sessions=db.scalars(select(Interview).order_by(Interview.created_at)).all(); turns=[t for s in sessions for t in s.turns if t.score is not None]; attempts=db.scalars(select(Attempt)).all()
    if home:
        st.markdown('<div class="hero"><div class="eyebrow">YOUR NEXT OPPORTUNITY STARTS HERE</div><h1>Practice with purpose.<br>Interview with confidence.</h1><p>Personalized practice, thoughtful feedback, and a clearer path forward.</p></div>',unsafe_allow_html=True)
    else: title('Performance Analytics','Your progress, grounded in actual practice.')
    a,b,c,d=st.columns(4); a.metric('Interviews',len(sessions)); b.metric('Answers evaluated',len(turns)); c.metric('Average score',f'{sum(t.score for t in turns)/len(turns):.1f}/10' if turns else '—'); d.metric('Aptitude attempts',len(attempts))
    if not turns and not attempts:
        st.markdown('### Your journey starts here'); st.info('Complete an AI mock interview or aptitude question to see your real progress here.'); return
    if turns:
        rows=[{'Date':t.created_at,'Score':t.score,'Category':s.category,'Role':s.role} for s in sessions for t in s.turns if t.score is not None]; frame=pd.DataFrame(rows)
        st.subheader('Your performance over time'); st.plotly_chart(px.line(frame,x='Date',y='Score',markers=True,range_y=[0,10]),use_container_width=True)
        if not home: st.plotly_chart(px.bar(frame.groupby('Category',as_index=False)['Score'].mean(),x='Category',y='Score',range_y=[0,10],title='Average score by category'),use_container_width=True)
    if attempts: st.caption(f'Aptitude: {sum(a.correct for a in attempts)} correct out of {len(attempts)} attempts.')
    st.caption('Scores are preparation indicators, not hiring probabilities or employer assessments.')

def history(db):
    title('Interview History','Revisit your answers, feedback and reports.')
    sessions=db.scalars(select(Interview).order_by(Interview.id.desc())).all()
    if not sessions: st.info('Your completed and in-progress interviews will appear here.'); return
    s=st.selectbox('Select an interview',sessions,format_func=lambda x:f'#{x.id} · {x.created_at.date()} · {x.role} · {x.category} · {x.status}')
    data=report_data(s); st.write(f'**Difficulty:** {s.difficulty}  |  **Questions answered:** {sum(bool(t.answer) for t in s.turns)}  |  **Duration goal:** {s.duration} min')
    for i,t in enumerate(s.turns,1):
        with st.expander(f'{i}. {t.question}'):
            st.write('**Answer:**',t.answer or 'Not answered'); st.write('**Score:**',f'{t.score}/10' if t.score is not None else 'Not evaluated')
            if t.feedback: st.json(json.loads(t.feedback))
    a,b=st.columns(2); a.download_button('Download JSON',json.dumps(data,ensure_ascii=False,indent=2),file_name=f'interview-{s.id}.json',mime='application/json')
    b.download_button('Download PDF',pdf_report(data),file_name=f'interview-{s.id}.pdf',mime='application/pdf')
    if st.checkbox('Confirm deletion of this interview') and st.button('Delete interview'):
        db.delete(s); db.commit(); st.rerun()

def settings(db):
    title('Settings & Profile','Your profile personalizes future interviews.')
    p=profile(db)
    with st.form('profile'):
        cols=st.columns(2); fields=['Display name','Education','Degree','College or institution','Graduation year','Target role','Technical skills','Programming languages','Preparation goals','Target companies']
        values={f:cols[i%2].text_input(f,value=p.get(f,'')) for i,f in enumerate(fields)}
        values['Experience level']=st.selectbox('Experience level',['Student','Fresher','Entry-level','Experienced professional'],index=['Student','Fresher','Entry-level','Experienced professional'].index(p.get('Experience level','Student')))
        values['Preferred language']=st.selectbox('Preferred language',['English','Tamil','Hindi','Hinglish','Telugu','Kannada'],index=['English','Tamil','Hindi','Hinglish','Telugu','Kannada'].index(p.get('Preferred language','English')))
        if st.form_submit_button('Save profile',type='primary'):
            row=db.get(Profile,1) or Profile(id=1); row.data=json.dumps(values); db.add(row); db.commit(); st.success('Profile saved.')
    st.divider(); st.subheader('Privacy & data')
    st.write('This is a single-user local application without authentication. Anyone with access to this app or its SQLite file can read its data. Do not deploy publicly without access controls. Gemini receives content you submit for AI features; Google speech services receive audio or text when used. Audio is not saved by this app.')
    if st.checkbox('I understand this permanently deletes local profile, documents, interviews, bookmarks, attempts and roadmaps') and st.button('Delete all local data'):
        for model in [Interview,Document,Bookmark,Attempt,Roadmap,Profile]:
            for row in db.scalars(select(model)).all(): db.delete(row)
        db.commit(); st.success('Local data deleted.')

with Session() as db:
    if page=='Home Dashboard': analytics(db,True)
    elif page=='AI Mock Interview': interview_ui(db)
    elif page=='Voice Interview': interview_ui(db,True)
    elif page=='Resume Analyzer': docs_ui(db,'resume')
    elif page=='Job Description Analyzer': docs_ui(db,'job')
    elif page=='Technical Practice': practice(db,'Technical')
    elif page=='HR & Behavioral Practice': practice(db,'HR & Behavioral')
    elif page=='Aptitude Practice': aptitude(db)
    elif page=='Coding Interview': coding()
    elif page=='Learning Roadmap': roadmap(db)
    elif page=='Interview History': history(db)
    elif page=='Performance Analytics': analytics(db)
    elif page=='Settings': settings(db)
    elif page=='Skill Gap Analyzer':
        title('Skill Gap Analyzer','Identify what is demonstrated and what needs further evidence.')
        resume=latest(db,'resume'); job=latest(db,'job'); p=profile(db)
        candidate=st.text_area('Candidate skills or resume text',value=(resume.content if resume else '')+' '+p.get('Technical skills','')+' '+p.get('Programming languages',''),height=160)
        required=st.text_area('Job description or required skills',value=job.content if job else '',height=160)
        if st.button('Compare skills',type='primary'):
            match,missing,gap=skill_gap(candidate,required); st.write('**Matching:**',', '.join(match) or 'None recognized'); st.write('**Not demonstrated:**',', '.join(missing) or 'None recognized'); st.metric('Unmatched recognized requirements',f'{gap}%' if gap is not None else 'Not available'); st.caption('Exact matching against a limited built-in skill vocabulary. Absence is not evidence of inability; this is not a hiring probability.')
    elif page=='Question Bank':
        title('Question Bank','Curated practice prompts, ready when you are.')
        query=st.text_input('Search questions or topics'); cat=st.selectbox('Category',['All']+sorted(set(q[0] for q in QUESTIONS)))
        filtered=[q for q in QUESTIONS if (cat=='All' or q[0]==cat) and query.lower() in ' '.join(q).lower()]
        for q in filtered:
            with st.expander(f'{q[0]} · {q[1]} · {q[2]}'):
                st.write(q[3])
                if st.button('Bookmark',key=q[3]):
                    if not db.scalars(select(Bookmark).where(Bookmark.question==q[3])).first(): db.add(Bookmark(question=q[3],category=q[0])); db.commit()
                    st.success('Bookmarked')
        st.subheader('Bookmarks')
        for b in db.scalars(select(Bookmark)).all():
            a,c=st.columns([5,1]); a.write(b.question)
            if c.button('Remove',key=f'bookmark_{b.id}'): db.delete(b); db.commit(); st.rerun()
