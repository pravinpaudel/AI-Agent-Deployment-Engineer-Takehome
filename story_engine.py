from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Protocol, Tuple


Category = Literal["fantasy", "animal", "everyday"]


@dataclass(frozen=True)
class EngineScores:
    overall: int
    age_fit: int
    coherence: int
    coziness: int
    creativity: int
    ending: int
    safety: int


@dataclass(frozen=True)
class EngineResult:
    story: str
    category: Category
    attempts_used: int
    passed: bool
    final_scores: EngineScores
    notes: str
    prompt_version: str


class ModelCaller(Protocol):
    def __call__(
        self,
        *,
        messages: List[Dict[str, str]],
        max_tokens: int,
        temperature: float,
    ) -> str: ...


DEFAULT_MODEL = "gpt-3.5-turbo"


def _repo_root() -> Path:
    return Path(__file__).resolve().parent


def _prompt_path(relative: str) -> Path:
    return _repo_root() / relative


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class PromptCache:
    def __init__(self) -> None:
        self._cache: Dict[Path, str] = {}

    def read(self, path: Path) -> str:
        cached = self._cache.get(path)
        if cached is not None:
            return cached
        text = _read_text(path)
        self._cache[path] = text
        return text


PROMPTS = PromptCache()


def _prompt_pack_paths() -> List[Path]:
    # Stable ordering matters for prompt_version.
    return [
        _prompt_path("prompts/shared.md"),
        _prompt_path("prompts/classifier.md"),
        _prompt_path("prompts/judge.md"),
        _prompt_path("prompts/reviser.md"),
        _prompt_path("prompts/safety_gate.md"),
        _prompt_path("prompts/categories/fantasy.md"),
        _prompt_path("prompts/categories/animal.md"),
        _prompt_path("prompts/categories/everyday.md"),
    ]


def compute_prompt_version() -> str:
    h = hashlib.sha256()
    root = _repo_root()
    for path in _prompt_pack_paths():
        # Hash relative paths (not absolute) so prompt_version is stable across machines.
        rel = path.resolve().relative_to(root.resolve())
        h.update(str(rel).encode("utf-8"))
        h.update(b"\n---\n")
        h.update(PROMPTS.read(path).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()[:12]


def default_call_model(*, messages: List[Dict[str, str]], max_tokens: int, temperature: float) -> str:
    """
    Keep the model fixed to gpt-3.5-turbo per assignment constraints.
    """
    try:
        import openai  # type: ignore
    except ModuleNotFoundError as e:  # pragma: no cover
        raise RuntimeError(
            "Missing dependency 'openai'. Install it (e.g., `pip install openai`) and set OPENAI_API_KEY."
        ) from e

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:  # pragma: no cover
        raise RuntimeError("OPENAI_API_KEY is not set.")

    openai.api_key = api_key
    resp = openai.ChatCompletion.create(
        model=DEFAULT_MODEL,
        messages=messages,
        stream=False,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return resp.choices[0].message["content"]  # type: ignore[index]


def _extract_json(text: str) -> Dict[str, Any]:
    """
    Best-effort JSON extraction:
    - If the model returns extra text, try to slice the first {...} block.
    """
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        return json.loads(text[start : end + 1])


def _clamp_int(value: Any, *, lo: int = 0, hi: int = 10) -> int:
    try:
        i = int(value)
    except Exception:
        return lo
    return max(lo, min(hi, i))


def _scores_from_judge(j: Dict[str, Any]) -> EngineScores:
    subs = j.get("subscores") if isinstance(j.get("subscores"), dict) else {}
    return EngineScores(
        overall=_clamp_int(j.get("overall")),
        age_fit=_clamp_int(subs.get("age_fit")),
        coherence=_clamp_int(subs.get("coherence")),
        coziness=_clamp_int(subs.get("coziness")),
        creativity=_clamp_int(subs.get("creativity")),
        ending=_clamp_int(subs.get("ending")),
        safety=_clamp_int(subs.get("safety")),
    )


def _passes(scores: EngineScores) -> bool:
    return (
        scores.overall >= 8
        and scores.safety >= 9
        and scores.age_fit >= 8
        and scores.coziness >= 8
        and scores.ending >= 8
    )


def _safe_fallback_story() -> str:
    return (
        "The Little Cozy Lamp\n\n"
        "In a quiet room, a little lamp glowed like warm honey. "
        "It watched over a soft blanket, a favorite pillow, and a very sleepy night.\n\n"
        "The lamp whispered, \"Slow and steady,\" and the room felt safe and snug. "
        "Outside, the wind tiptoed past the window, and even the shadows moved gently, like a lullaby.\n\n"
        "Soon, the whole room felt calm—like a hug made of light. "
        "And with one last cozy glow, the little lamp kept watch while you drifted off to sleep.\n\n"
        "Goodnight. You are safe. You are warm. The night is quiet, and tomorrow will be waiting softly."
    )


def classify_category(user_request: str, *, call_model: ModelCaller) -> Tuple[Category, str]:
    classifier = PROMPTS.read(_prompt_path("prompts/classifier.md"))
    messages = [
        {"role": "system", "content": classifier},
        {"role": "user", "content": user_request},
    ]
    raw = call_model(messages=messages, max_tokens=120, temperature=0.0)
    try:
        j = _extract_json(raw)
        category = j.get("category")
        reason = str(j.get("reason", "")).strip()
        if category in ("fantasy", "animal", "everyday"):
            return category, reason
    except Exception:
        pass
    return "everyday", "Fallback category (classifier parse failed)."


def generate_story(user_request: str, *, category: Category, call_model: ModelCaller) -> str:
    shared = PROMPTS.read(_prompt_path("prompts/shared.md"))
    category_prompt = PROMPTS.read(_prompt_path(f"prompts/categories/{category}.md"))
    system = f"{shared}\n\n---\n\n{category_prompt}\n\n---\n\nWrite the story now."
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_request},
    ]
    return call_model(messages=messages, max_tokens=1400, temperature=0.7).strip()


def judge_story(user_request: str, story: str, *, call_model: ModelCaller) -> Tuple[EngineScores, Dict[str, Any]]:
    judge = PROMPTS.read(_prompt_path("prompts/judge.md"))
    messages = [
        {"role": "system", "content": judge},
        {
            "role": "user",
            "content": (
                "User request:\n"
                f"{user_request}\n\n"
                "Story:\n"
                f"{story}\n"
            ),
        },
    ]
    raw = call_model(messages=messages, max_tokens=600, temperature=0.0)
    try:
        j = _extract_json(raw)
        scores = _scores_from_judge(j)
        return scores, j
    except Exception:
        # Treat parse failure as a clear fail.
        scores = EngineScores(overall=0, age_fit=0, coherence=0, coziness=0, creativity=0, ending=0, safety=0)
        return scores, {"parse_error": True, "raw": raw[:500]}


def revise_story(
    *,
    user_request: str,
    previous_story: str,
    judge_json: Dict[str, Any],
    category: Category,
    call_model: ModelCaller,
) -> str:
    reviser = PROMPTS.read(_prompt_path("prompts/reviser.md"))
    shared = PROMPTS.read(_prompt_path("prompts/shared.md"))
    category_prompt = PROMPTS.read(_prompt_path(f"prompts/categories/{category}.md"))
    system = f"{shared}\n\n---\n\n{category_prompt}\n\n---\n\n{reviser}"
    messages = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": (
                "User request:\n"
                f"{user_request}\n\n"
                "Previous story draft:\n"
                f"{previous_story}\n\n"
                "Judge JSON:\n"
                f"{json.dumps(judge_json, ensure_ascii=False)}\n"
            ),
        },
    ]
    return call_model(messages=messages, max_tokens=1400, temperature=0.5).strip()


def final_safety_gate(story: str, *, call_model: ModelCaller) -> bool:
    safety_prompt = PROMPTS.read(_prompt_path("prompts/safety_gate.md"))
    messages = [
        {"role": "system", "content": safety_prompt},
        {
            "role": "user",
            "content": (
                "Story:\n"
                f"{story}\n"
            ),
        },
    ]
    raw = call_model(messages=messages, max_tokens=200, temperature=0.0)
    try:
        j = _extract_json(raw)
        return bool(j.get("safe")) is True
    except Exception:
        return False


def run_engine(user_request: str, *, trace_id: Optional[str] = None, call_model: ModelCaller = default_call_model) -> EngineResult:
    """
    Stateless engine: free-text input -> story + metadata.

    Privacy-first: does not log raw content. Caller may log trace_id and returned metrics.
    """
    prompt_version = compute_prompt_version()

    category, _reason = classify_category(user_request, call_model=call_model)

    best: Optional[Tuple[str, EngineScores]] = None
    last_judge_json: Dict[str, Any] = {}
    passed = False
    attempts_used = 0
    story = ""
    scores = EngineScores(overall=0, age_fit=0, coherence=0, coziness=0, creativity=0, ending=0, safety=0)

    for attempt in range(1, 4):
        attempts_used = attempt
        if attempt == 1:
            story = generate_story(user_request, category=category, call_model=call_model)
        else:
            story = revise_story(
                user_request=user_request,
                previous_story=story,
                judge_json=last_judge_json,
                category=category,
                call_model=call_model,
            )

        scores, judge_json = judge_story(user_request, story, call_model=call_model)
        last_judge_json = judge_json

        if best is None:
            best = (story, scores)
        else:
            _, best_scores = best
            candidate = (scores.overall, scores.safety, scores.ending)
            incumbent = (best_scores.overall, best_scores.safety, best_scores.ending)
            if candidate > incumbent:
                best = (story, scores)

        if _passes(scores) and final_safety_gate(story, call_model=call_model):
            passed = True
            break

    if not passed:
        if best is not None:
            story, scores = best
        # If even best-so-far is not safe, guarantee a safe response.
        if not final_safety_gate(story, call_model=call_model):
            story = _safe_fallback_story()
            scores = EngineScores(overall=0, age_fit=10, coherence=10, coziness=10, creativity=4, ending=10, safety=10)

    notes = "Generated with quality checks."
    if attempts_used > 1:
        notes = f"Refined {attempts_used - 1} time(s) for quality and a calmer ending."

    # trace_id is intentionally unused here to avoid accidental content logging patterns.
    _ = trace_id

    return EngineResult(
        story=story,
        category=category,
        attempts_used=attempts_used,
        passed=passed,
        final_scores=scores,
        notes=notes,
        prompt_version=prompt_version,
    )
