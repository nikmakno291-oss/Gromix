from __future__ import annotations
import json, os, subprocess, urllib.error, urllib.request
from .memory import read_memory
LANGUAGES={"auto":"языке пользователя","ru":"русском","en":"английском","de":"немецком","fr":"французском","es":"испанском","it":"итальянском","pt":"португальском","tr":"турецком","uk":"украинском","pl":"польском","zh":"китайском","ja":"японском","ko":"корейском","ar":"арабском","hi":"хинди"}
def _wifi_ssid() -> str:
    if os.name != "nt": return ""
    try:
        raw=subprocess.check_output(["netsh","wlan","show","interfaces"],stderr=subprocess.DEVNULL,timeout=4,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).decode("utf-8",errors="ignore")
        for line in raw.splitlines():
            if line.strip().lower().startswith("ssid") and "bssid" not in line.lower():
                return line.split(":",1)[1].strip()
    except Exception: pass
    return ""
def _active_endpoint(settings: dict) -> str:
    default=str(settings.get("api_base_url","")).strip().rstrip("/")
    try:
        profiles=json.loads(settings.get("network_endpoints","{}"))
        if isinstance(profiles,dict):
            ssid=_wifi_ssid()
            candidate=profiles.get(ssid,"")
            if isinstance(candidate,str) and candidate.strip(): return candidate.strip().rstrip("/")
    except (ValueError,TypeError): pass
    return default
def answer(message: str, settings: dict) -> str:
    base=_active_endpoint(settings)
    model=str(settings.get("api_model","")).strip()
    if not base or not model:
        return "HTTP API ещё не настроирован. Открой «Настройки ИИ» и укажи адрес сервера и название модели."
    if not base.startswith(("http://","https://")):
        return "Неверный адрес API: используй полный адрес, начинающийся с http:// или https://."
    history=read_memory()[-8:] if settings.get("memory_enabled",True) else []
    language=LANGUAGES.get(settings.get("language","auto"),"языке пользователя")
    system=(f"Ты Gromix — ИИ-помощник. Отвечай на {language}; при авто-режиме определи язык сообщения. "
    f"Стиль: {settings.get('tone','friendly')}. Режим: {settings.get('mode','universal')}. "
    f"Креативность: {settings.get('creativity',55)}/100. Подробность: {settings.get('detail',60)}/100. "
    f"Самостоятельность: {settings.get('independence',65)}/100. "
    f"Юмор: {'разрешён, уровень '+str(settings.get('humor_level',25))+'/100' if settings.get('humor',True) else 'отключён'}. "
    f"Длина ответа: {settings.get('answer_length','normal')}. Будь честным, не выдумывай факты и соблюдай безопасные ограничения.")
    messages=[{"role":"system","content":system}]
    for item in history:
        if item.get("user"): messages.append({"role":"user","content":str(item["user"])})
        if item.get("assistant"): messages.append({"role":"assistant","content":str(item["assistant"])})
    messages.append({"role":"user","content":message})
    payload=json.dumps({"model":model,"messages":messages,"temperature":max(0,min(1.5,float(settings.get("creativity",55))/100))},ensure_ascii=False).encode("utf-8")
    headers={"Content-Type":"application/json"}
    key=str(settings.get("api_key","")).strip()
    if key: headers["Authorization"]="Bearer "+key
    request=urllib.request.Request(base+"/v1/chat/completions",data=payload,headers=headers,method="POST")
    try:
        with urllib.request.urlopen(request,timeout=90) as response: data=json.loads(response.read().decode("utf-8"))
        return str(data["choices"][0]["message"]["content"]).strip() or "Сервер вернул пустой ответ."
    except urllib.error.HTTPError as exc:
        detail=exc.read(1000).decode("utf-8",errors="replace")
        return f"Ошибка HTTP API ({exc.code}): {detail or exc.reason}"
    except (urllib.error.URLError,TimeoutError,json.JSONDecodeError,KeyError,IndexError,TypeError,OSError) as exc:
        return f"Не удалось связаться с HTTP API: {exc}. Проверь Wi-Fi, адрес сервера и модель."
