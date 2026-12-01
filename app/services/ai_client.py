import base64
import io
import json
import os
import threading
import time
from typing import Any, List, Optional

import PIL.Image
import requests

from app.core.config import settings

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
_LOCK = threading.Lock()
_RR_COUNTER = 0
_COOLDOWNS: dict[tuple[str, str], float] = {}


def get_api_keys() -> List[str]:
    """Return deduplicated Gemini API keys from GEMINI_API_KEYS and GEMINI_API_KEY."""
    raw_items: List[str] = []
    if settings.GEMINI_API_KEYS:
        for sep in (";", "\n"):
            settings.GEMINI_API_KEYS = settings.GEMINI_API_KEYS.replace(sep, ",")
        raw_items.extend(settings.GEMINI_API_KEYS.split(","))
    if settings.GEMINI_API_KEY:
        raw_items.append(settings.GEMINI_API_KEY)

    keys: List[str] = []
    seen = set()
    for item in raw_items:
        cleaned = item.strip().strip('"').strip("'")
        if not cleaned or cleaned in ("TU_API_KEY_AQUI", "tu_gemini_api_key"):
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            keys.append(cleaned)
    return keys


def has_configured_api_keys() -> bool:
    """Return True if at least one valid Gemini API key is configured."""
    return len(get_api_keys()) > 0


def _normalize_model_id(model_name: str) -> str:
    cleaned = (model_name or "").strip().strip('"').strip("'")
    if cleaned.startswith("models/"):
        cleaned = cleaned[len("models/"):]
    return cleaned


def get_model_chain() -> List[str]:
    """Return ordered, deduplicated list of primary + fallback model IDs."""
    candidates: List[str] = []
    if settings.GEMINI_MODEL:
        candidates.append(_normalize_model_id(settings.GEMINI_MODEL))
    if settings.GEMINI_FALLBACK_MODELS:
        for m in settings.GEMINI_FALLBACK_MODELS.split(","):
            norm = _normalize_model_id(m)
            if norm:
                candidates.append(norm)

    if not candidates:
        candidates = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemma-4-26b-a4b-it"]

    chain: List[str] = []
    seen = set()
    for m in candidates:
        if m and m not in seen:
            seen.add(m)
            chain.append(m)
    return chain


def _next_start_index(total_keys: int) -> int:
    global _RR_COUNTER
    with _LOCK:
        idx = _RR_COUNTER % total_keys
        _RR_COUNTER += 1
        return idx


def _is_cooling_down(key: str, model_id: str) -> bool:
    now = time.monotonic()
    with _LOCK:
        until = _COOLDOWNS.get((key, model_id), 0.0)
        if until <= now:
            _COOLDOWNS.pop((key, model_id), None)
            return False
        return True


def _set_cooldown(key: str, model_id: str, seconds: float) -> None:
    with _LOCK:
        _COOLDOWNS[(key, model_id)] = time.monotonic() + seconds


def _encode_image_part(image_path: str) -> Optional[dict]:
    """Load, resize if needed, and encode an image file as a Gemini inlineData part."""
    if not image_path or not os.path.exists(image_path):
        return None
    with PIL.Image.open(image_path) as img:
        if img.mode in ("RGBA", "LA", "P"):
            background = PIL.Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        img.thumbnail((1600, 1600), PIL.Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {"inlineData": {"mimeType": "image/jpeg", "data": b64}}


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    if "```json" in text:
        text = text.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in text:
        text = text.split("```", 1)[1].split("```", 1)[0].strip()

    # Si un modelo de respaldo agrega texto antes/después del JSON, extraer el bloque JSON
    if not (text.startswith("{") or text.startswith("[")):
        obj_start = text.find("{")
        arr_start = text.find("[")
        candidates = [idx for idx in (obj_start, arr_start) if idx != -1]
        if candidates:
            start = min(candidates)
            end_char = "}" if text[start] == "{" else "]"
            end = text.rfind(end_char)
            if end > start:
                text = text[start:end + 1]
    return text.strip()


def generate_gemini_text(
    prompt: str,
    image_paths: Optional[List[str]] = None,
    temperature: float = 0.2,
    json_mode: bool = True,
    timeout: int = 45,
) -> str:
    """
    Execute a Gemini generateContent request with thread-safe round-robin API key rotation
    and automatic model fallback on 429/5xx/network errors.
    """
    keys = get_api_keys()
    if not keys:
        raise RuntimeError("No hay GEMINI_API_KEY / GEMINI_API_KEYS configuradas.")

    parts: List[dict[str, Any]] = [{"text": prompt}]
    if image_paths:
        for path in image_paths:
            img_part = _encode_image_part(path)
            if img_part:
                parts.append(img_part)

    models = get_model_chain()
    last_error: Optional[Exception] = None
    start_idx = _next_start_index(len(keys))
    ordered_keys = keys[start_idx:] + keys[:start_idx]

    for model_id in models:
        # Try healthy keys first, then cooling-down keys if all keys are currently throttled
        healthy_keys = [k for k in ordered_keys if not _is_cooling_down(k, model_id)]
        candidate_keys = healthy_keys if healthy_keys else ordered_keys

        supports_json_mime = not model_id.startswith("gemma-")
        gen_config: dict[str, Any] = {"temperature": temperature}
        if json_mode and supports_json_mime:
            gen_config["responseMimeType"] = "application/json"

        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": gen_config,
        }
        url = f"{_GEMINI_API_BASE}/{model_id}:generateContent"

        for api_key in candidate_keys:
            try:
                resp = requests.post(
                    url,
                    headers={
                        "x-goog-api-key": api_key,
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=timeout,
                )

                if resp.status_code == 400 and json_mode and "responseMimeType" in gen_config:
                    # Retry without responseMimeType if a model variant rejects it
                    fallback_payload = {
                        "contents": [{"parts": parts}],
                        "generationConfig": {"temperature": temperature},
                    }
                    resp = requests.post(
                        url,
                        headers={
                            "x-goog-api-key": api_key,
                            "Content-Type": "application/json",
                        },
                        json=fallback_payload,
                        timeout=timeout,
                    )

                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    if not candidates:
                        raise RuntimeError(f"Respuesta vacía de {model_id}: {resp.text[:200]}")
                    resp_parts = candidates[0].get("content", {}).get("parts", [])
                    raw_text = "".join(p.get("text", "") for p in resp_parts).strip()
                    if not raw_text:
                        raise RuntimeError(f"Sin contenido de texto en {model_id}")
                    return _strip_code_fences(raw_text) if json_mode else raw_text

                if resp.status_code == 429:
                    _set_cooldown(api_key, model_id, 65.0)
                    last_error = RuntimeError(f"429 cuota excedida en {model_id} (key {api_key[:8]}...)")
                    continue

                if resp.status_code in (500, 502, 503, 504):
                    _set_cooldown(api_key, model_id, 20.0)
                    last_error = RuntimeError(f"{resp.status_code} en {model_id}: {resp.text[:160]}")
                    continue

                if resp.status_code in (401, 403):
                    _set_cooldown(api_key, model_id, 300.0)
                    last_error = RuntimeError(f"{resp.status_code} clave inválida/bloqueada ({api_key[:8]}...)")
                    continue

                if resp.status_code == 404:
                    last_error = RuntimeError(f"404 modelo no disponible ({model_id})")
                    break  # Skip remaining keys for a missing model

                last_error = RuntimeError(f"HTTP {resp.status_code} en {model_id}: {resp.text[:200]}")
            except Exception as exc:
                _set_cooldown(api_key, model_id, 15.0)
                last_error = exc

    raise last_error or RuntimeError("Todos los modelos y API keys de Gemini fallaron.")


def generate_gemini_json(
    prompt: str,
    image_paths: Optional[List[str]] = None,
    temperature: float = 0.2,
    timeout: int = 45,
) -> Any:
    """Call generate_gemini_text in JSON mode and parse the resulting JSON."""
    raw = generate_gemini_text(
        prompt=prompt,
        image_paths=image_paths,
        temperature=temperature,
        json_mode=True,
        timeout=timeout,
    )
    return json.loads(raw)
