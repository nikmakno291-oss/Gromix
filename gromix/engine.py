from __future__ import annotations
import json, urllib.error, urllib.request
from .memory import read_memory
LANGUAGES={"auto":"языке пользователя","ru":"русском","en":"английском","de":"немецком","fr":"французском","es":"испанском","it":"итальянском","pt":"португальском","tr":"турецком","uk":"украинском","pl":"польском","zh":"китайском","ja":"японском","ko":"корейском","ar":"арабском","hi":"хинди"}
def _ollama_answer(message: str, settings: dict) -> str | None:
    if not settings.get("ollama_enabled"): return None
    base=str(settings.get("ollama_url","http://localhost:11434")).rstrip("/")
    model=str(settings.get("ollama_model","qwen2.5:0.5b")).strip()
    history=read_memory()[-8:] if settings.get("memory_enabled",True) else []
    context="\n".join(f'Пользователь: {x.get("user","")}\nGromix: {x.get("assistant","")}' for x in history)
    language=LANGUAGES.get(settings.get("language","auto"),"языке пользователя")
    prompt=(f"Ты Gromix — ИИ-помощник. Отвечай на {language}; при авто-режиме определи язык сообщения и отвечай на нём. "
    f"Стиль: {settings.get('tone','friendly')}. Режим: {settings.get('mode','universal')}. "
    f"Креативность: {settings.get('creativity',55)}/100. Подробность: {settings.get('detail',60)}/100. "
    f"Самостоятельность: {settings.get('independence',65)}/100. "
    f"Юмор: {'разрешён, уровень '+str(settings.get('humor_level',25))+'/100' if settings.get('humor',True) else 'отключён'}. "
    f"Контекст: {context}\nБудь честным, не выдумывай факты. Соблюдай безопасные ограничения.\nСообщение: {message}")
    payload=json.dumps({"model":model,"prompt":prompt,"stream":False}).encode("utf-8")
    request=urllib.request.Request(f"{base}/api/generate",data=payload,headers={"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(request,timeout=120) as response: data=json.loads(response.read().decode("utf-8"))
        return data.get("response","").strip() or "Локальная модель вернула пустой ответ."
    except (urllib.error.URLError,TimeoutError,json.JSONDecodeError,OSError) as exc:
        return f"Не удалось связаться с Ollama: {exc}. Проверь адрес, сервис и название модели."
def answer(message: str, settings: dict) -> str:
    local=_ollama_answer(message,settings)
    if local is not None: return local
    lowered=message.strip().casefold()
    if any(x in lowered for x in ("как тебя зовут","твое имя","твоё имя","кто ты","what is your name","who are you")): return "Я Gromix — локальный ИИ-помощник. Для полноценных ответов подключи локальную языковую модель в настройках."
    if any(x in lowered for x in ("привет","здравствуй","hello","hi","hola","bonjour")): return "Привет! Я Gromix. Чем займёмся?"
    if any(x in lowered for x in ("помощь","что умеешь","help")): return "Я могу вести базовый диалог, хранить историю локально и подключаться к языковой модели через Ollama."
    return "Я получил сообщение, но сейчас работаю без языковой модели и не могу качественно ответить на произвольный вопрос. Подключи Ollama и укажи установленную модель в настройках."
