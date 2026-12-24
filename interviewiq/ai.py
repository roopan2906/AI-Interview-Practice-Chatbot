"""Gemini boundary: bounded retries, validated JSON, no fabricated fallback scores."""
import json, os, time
from pydantic import BaseModel, Field, ValidationError
from google import genai
from google.genai import types

class AIError(Exception): pass
class Question(BaseModel):
    question: str = Field(min_length=5)
class Evaluation(BaseModel):
    technical_correctness: float = Field(ge=0, le=10)
    relevance: float = Field(ge=0, le=10)
    completeness: float = Field(ge=0, le=10)
    clarity: float = Field(ge=0, le=10)
    logical_structure: float = Field(ge=0, le=10)
    practical_understanding: float = Field(ge=0, le=10)
    communication_quality: float = Field(ge=0, le=10)
    strengths: list[str]
    missing_points: list[str]
    mistakes: list[str]
    suggestions: list[str]
    improved_answer: str
    follow_up: str
    topics: list[str]
    star_feedback: str = ''
    verification_notes: str = ''
class TaskList(BaseModel):
    tasks: list[str] = Field(min_length=1, max_length=100)

def weighted_score(e: Evaluation, weights=None):
    weights = weights or {'technical_correctness': 2, 'relevance': 2, 'completeness': 1.5, 'clarity': 1, 'logical_structure': 1, 'practical_understanding': 1.5, 'communication_quality': 1}
    if not weights or any(v < 0 for v in weights.values()) or not sum(weights.values()): raise ValueError('Weights must be nonnegative and have a positive sum')
    return round(sum(getattr(e, k) * v for k, v in weights.items()) / sum(weights.values()), 2)

def generate(prompt: str, schema=None):
    key = os.getenv('GEMINI_API_KEY', '').strip()
    if not key: raise AIError('Add GEMINI_API_KEY to your .env file and restart the app. No scores have been generated.')
    try: client = genai.Client(api_key=key)
    except Exception: raise AIError('Could not initialize Gemini. Check your API configuration.') from None
    config = types.GenerateContentConfig(temperature=0.4, response_mime_type='application/json', response_json_schema=schema.model_json_schema()) if schema else types.GenerateContentConfig(temperature=0.4)
    for attempt in range(3):
        try:
            response = client.models.generate_content(model=os.getenv('GEMINI_MODEL') or 'gemini-2.5-flash', contents=prompt, config=config)
            if not response.text: raise ValueError('Empty response')
            return schema.model_validate_json(response.text) if schema else response.text
        except (ValidationError, ValueError):
            raise AIError('The AI returned an incomplete or invalid response. Please retry.') from None
        except Exception as exc:
            status = getattr(exc, 'code', None)
            if attempt < 2 and (status in (429, 500, 502, 503, 504) or isinstance(exc, (TimeoutError, ConnectionError))):
                time.sleep(2 ** attempt); continue
            raise AIError('Gemini is unavailable or rejected the request. Check your key, quota, model and network, then retry.') from None

def question(context):
    return generate('Act as a professional interviewer. Ask exactly one fresh question based on the context below. Avoid all prior questions; follow up on the latest answer when useful. Keep technical terms intact. Do not invent candidate experience. Return JSON.\n' + json.dumps(context, ensure_ascii=False), Question).question

def evaluate(question_text, answer, category, language):
    if not answer.strip(): raise ValueError('Please enter an answer.')
    prompt = f'''Evaluate this interview answer in {language}. Category: {category}. Question: {question_text}\nAnswer: {answer}\nScore each dimension 0–10 based on evidence. Do not reward verbosity or confident incorrect claims. Distinguish accuracy from communication; flag uncertain factual claims in verification_notes. For behavioral answers include STAR situation, task, action, result assessment in star_feedback. Never invent personal achievements: use clearly marked placeholders in sample answers. Give constructive actionable feedback and a follow-up. Return JSON.'''
    return generate(prompt, Evaluation)
