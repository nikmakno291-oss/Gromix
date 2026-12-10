from __future__ import annotations

import ast
import json
import math
import operator
import re
from pathlib import Path

from .memory import read_memory
from .builtin_data import sync_builtin_dictionaries
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BUILTIN_FILE = Path(__file__).with_name("core_knowledge.jsonl")
KNOWLEDGE_DIR = ROOT / "knowledge"
CORE_VERSION = "0.1.0"

STOPWORDS = set("""
а без более бы был была были было быть в вам вас весь во вот все всего где да даже для до его ее если есть ещё же за здесь и из или им их к как ко когда кто ли либо мне может мы на над наш не него нее нет ни но ну о об один она они оно от очень по под при про с со так такой также там те тем то того тогда тот ты у уже что чтобы эта это этот я
the a an and are as at be but by for from in into is it its of on or our that the their then there these they this to was we were what when where which who with you your
""".split())

SUFFIXES = (
    "иями", "ями", "ами", "его", "ого", "ему", "ому", "ыми", "ими",
    "ать", "ять", "ить", "ться", "ешь", "ете", "ишь", "ите", "ают",
    "яют", "уют", "ают", "ала", "яли", "али", "ами", "ах", "ях",
    "ой", "ый", "ая", "ое", "ые", "ий", "ых", "ую", "юю",
    "ов", "ев", "ам", "ям", "ом", "ем", "ах", "ях", "а", "я",
    "ы", "и", "у", "ю", "е", "о", "s", "es", "ed", "ing"
)

SYNONYMS = {
    "процессор": {"cpu", "центральный", "вычисления"},
    "цп": {"cpu", "процессор"},
    "оперативка": {"ram", "память"},
    "нейронка": {"нейросеть", "модель"},
    "ии": {"искусственный", "интеллект"},
    "ai": {"artificial", "intelligence"},
    "прога": {"программа", "программирование"},
    "сайт": {"веб", "страница", "html"},
    "интернет": {"сеть", "протокол"},
    "математика": {"число", "уравнение", "формула"},
    "физика": {"энергия", "сила", "скорость"},
    "животные": {"биология", "организм"},
    "растения": {"фотосинтез", "биология"},
}


def _stem(word: str) -> str:
    word = word.lower()
    for suffix in SUFFIXES:
        if len(word) - len(suffix) >= 4 and word.endswith(suffix):
            return word[:-len(suffix)]
    return word


def _tokens(text: str) -> list[str]:
    raw = re.findall(r"[a-zа-яё0-9_]{2,}", text.lower())
    result: list[str] = []
    for item in raw:
        if item in STOPWORDS:
            continue
        root = _stem(item)
        if root and root not in STOPWORDS:
            result.append(root)
        for extra in SYNONYMS.get(item, set()):
            result.append(_stem(extra))
    return result


def _split_text(text: str, limit: int = 900) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= limit:
            chunks.append(paragraph)
            continue
        sentences = re.split(r"(?<=[.!?。])\s+", paragraph)
        current = ""
        for sentence in sentences:
            if len(current) + len(sentence) + 1 > limit and current:
                chunks.append(current)
                current = ""
            if len(sentence) > limit:
                for start in range(0, len(sentence), limit):
                    chunks.append(sentence[start:start + limit])
            else:
                current = (current + " " + sentence).strip()
        if current:
            chunks.append(current)
    return chunks


def _load_records() -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    if BUILTIN_FILE.is_file():
        try:
            for line in BUILTIN_FILE.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                question = str(row.get("question", "")).strip()
                answer = str(row.get("answer", row.get("text", ""))).strip()
                if answer:
                    records.append({
                        "question": question,
                        "answer": answer,
                        "source": str(row.get("source", "Gromix Core")),
                    })
        except OSError:
            pass

    KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)
    sync_builtin_dictionaries(KNOWLEDGE_DIR)
    supported = {".txt", ".md", ".rst", ".csv", ".json", ".jsonl"}
    for file in KNOWLEDGE_DIR.rglob("*"):
        if not file.is_file() or file.suffix.lower() not in supported:
            continue
        if file.stat().st_size > 5_000_000:
            continue
        try:
            raw = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if file.suffix.lower() in {".json", ".jsonl"}:
            try:
                parsed = json.loads(raw) if file.suffix.lower() == ".json" else None
                rows = parsed if isinstance(parsed, list) else [parsed] if isinstance(parsed, dict) else []
                if file.suffix.lower() == ".jsonl":
                    rows = []
                    for line in raw.splitlines():
                        try:
                            item = json.loads(line)
                            if isinstance(item, dict):
                                rows.append(item)
                        except json.JSONDecodeError:
                            continue
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    q = str(row.get("question", row.get("title", ""))).strip()
                    a = str(row.get("answer", row.get("content", row.get("text", "")))).strip()
                    if a:
                        records.append({"question": q, "answer": a, "source": file.name})
                continue
            except (json.JSONDecodeError, OSError):
                pass
        for chunk in _split_text(raw):
            if len(chunk.strip()) >= 45:
                records.append({"question": "", "answer": chunk, "source": file.name})
    return records


def _score(query: str, records: list[dict[str, str]]) -> list[tuple[float, dict[str, str]]]:
    query_terms = _tokens(query)
    if not query_terms:
        return []
    documents: list[list[str]] = []
    for item in records:
        doc = _tokens(item.get("question", "") + " " + item.get("answer", ""))
        documents.append(doc)
    n_docs = len(documents)
    if not n_docs:
        return []
    average_length = sum(map(len, documents)) / max(1, n_docs)
    document_frequency: dict[str, int] = {}
    for doc in documents:
        for token in set(doc):
            document_frequency[token] = document_frequency.get(token, 0) + 1

    query_unique = set(query_terms)
    results: list[tuple[float, dict[str, str]]] = []
    for item, doc in zip(records, documents):
        frequencies: dict[str, int] = {}
        for token in doc:
            frequencies[token] = frequencies.get(token, 0) + 1
        length = len(doc)
        score = 0.0
        for token in query_unique:
            tf = frequencies.get(token, 0)
            if not tf:
                continue
            df = document_frequency.get(token, 0)
            inverse = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            denominator = tf + 1.5 * (1 - 0.75 + 0.75 * length / max(1.0, average_length))
            score += inverse * (tf * 2.5) / denominator
        combined = item.get("question", "") + " " + item.get("answer", "")
        if len(query.strip()) >= 5 and query.strip().lower() in combined.lower():
            score += 2.5
        results.append((score, item))
    results.sort(key=lambda pair: pair[0], reverse=True)
    return results


def relevant_context(question: str, limit: int = 4) -> str:
    """Return a compact set of relevant local knowledge snippets for a language model."""
    ranked = _score(question, _load_records())
    selected = [item for score, item in ranked if score >= 0.35][:max(1, min(limit, 8))]
    return "\n\n".join(
        f"[Источник: {item.get('source', 'Gromix Core')}] {item.get('answer', '').strip()}"
        for item in selected if item.get("answer")
    )


def _safe_calculation(text: str) -> str | None:
    match = re.fullmatch(r"\s*(?:сколько будет\s+)?([0-9\s().,+*/%\-^]+?)\s*[?=]?\s*", text.lower())
    if not match:
        return None
    expression = match.group(1).replace(",", ".").replace("^", "**").strip()
    if not expression or not re.search(r"[+*/%\-]", expression):
        return None
    if len(expression) > 90 or not re.fullmatch(r"[0-9\s().+*/%\-]+", expression):
        return None
    operators: dict[type, Any] = {
        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod, ast.Pow: operator.pow, ast.UAdd: operator.pos,
        ast.USub: operator.neg,
    }

    def evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            value = float(node.value)
            if abs(value) > 1_000_000_000:
                raise ValueError("number too large")
            return value
        if isinstance(node, ast.UnaryOp) and type(node.op) in operators:
            return operators[type(node.op)](evaluate(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8:
                raise ValueError("power too large")
            value = operators[type(node.op)](left, right)
            if not math.isfinite(value) or abs(value) > 1e15:
                raise ValueError("result too large")
            return value
        raise ValueError("unsupported expression")

    try:
        result = evaluate(ast.parse(expression, mode="eval"))
        if abs(result - round(result)) < 1e-10:
            return f"Ответ: {int(round(result))}"
        return f"Ответ: {result:.10g}"
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return None


def core_status() -> dict[str, Any]:
    records = _load_records()
    return {
        "ready": True,
        "mode": "local-core",
        "core_version": CORE_VERSION,
        "knowledge_items": len(records),
        "builtin_dictionaries": 2,
        "knowledge_files": sum(
            1 for p in KNOWLEDGE_DIR.rglob("*")
            if p.is_file() and p.suffix.lower() in {".txt", ".md", ".rst", ".csv", ".json", ".jsonl"}
        ),
        "model_kind": "Gromix local knowledge core",
    }


def answer(question: str, settings: dict | None = None) -> str:
    settings = settings or {}
    query = question.strip()
    if not query:
        return "Напиши вопрос, и я попробую найти ответ в своей базе знаний."

    calculation = _safe_calculation(query)
    if calculation:
        return calculation

    lowered = query.lower().strip(" !?.")
    if lowered in {"привет", "здравствуй", "здравствуйте", "добрый день", "доброе утро", "добрый вечер", "хай", "hello", "hi"}:
        return "Привет! Я Gromix Core 0.1. Могу искать ответы в своей локальной базе знаний, разбирать простые вычисления и работать с твоими документами."
    if any(phrase in lowered for phrase in ("кто ты", "что ты такое", "представься")):
        return "Я Gromix Core 0.1 — собственная локальная система поиска и обработки знаний проекта Gromix. Я не использую чужие веса языковых моделей. Сейчас отвечаю по встроенной базе и твоим локальным документам."
    if any(phrase in lowered for phrase in ("что ты умеешь", "твои возможности", "чем можешь помочь")):
        return "Я умею искать определения и объяснения в своей базе, отвечать на часть вопросов по математике, физике, биологии, программированию и информатике, выполнять простые вычисления и искать по добавленным тобой TXT/MD/JSON-документам. Это ранняя версия: свободная генерация длинных ответов собственной нейросетью ещё не реализована."

    # Reuse the previous topic only for clear follow-up phrases.
    follow_up_hints = ("а почему", "почему так", "а как", "как это", "а что", "что это",
                       "а дальше", "что дальше", "и почему", "а если", "а он", "а она")
    if len(_tokens(query)) <= 5 and any(hint in lowered for hint in follow_up_hints):
        history = read_memory()
        if history:
            previous = str(history[-1].get("user", "")).strip()
            if previous:
                query = previous + " " + query

    records = _load_records()
    ranked = _score(query, records)
    if not ranked or ranked[0][0] < 0.75:
        return (
            "Пока у меня нет достаточных собственных знаний для уверенного ответа на этот вопрос. "
            "Gromix Native Engine развивается: собственная языковая модель обучается отдельно, "
            "а я не подключаю сторонние ИИ-сервисы и не буду придумывать факты."
        )

    top_score, top = ranked[0]
    result = top["answer"].strip()
    source = top.get("source", "Gromix Core")
    detail = settings.get("answer_detail", "normal")
    if detail == "short":
        first_sentence = re.split(r"(?<=[.!?])\s+", result, maxsplit=1)
        if first_sentence:
            result = first_sentence[0]
    if detail == "detailed" and len(ranked) > 1 and ranked[1][0] >= max(0.9, top_score * 0.62):
        second = ranked[1][1]
        if second["answer"] != result:
            result += "\n\nДополнительно:\n" + second["answer"].strip()
            source += ", " + second.get("source", "локальные материалы")
    if source != "Gromix Core built-in knowledge":
        result += f"\n\nИсточник: {source}"
    return result


def connect_local_model(settings: dict | None = None) -> tuple[bool, str]:
    """Initialize the local Gromix Core knowledge system."""
    try:
        KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)
        _load_records()
        return True, ""
    except OSError as exc:
        return False, f"Не удалось открыть локальную базу знаний: {exc}"
