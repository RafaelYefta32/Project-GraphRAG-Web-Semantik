"""LLM opsional untuk merapikan kalimat jawaban + grounding check.

Default NONAKTIF (LLM_PROVIDER=none) kecuali ada key Gemini di environment/.env:
jawaban template sudah 100% berasal dari graf. Bila diaktifkan (Gemini, Hugging Face
Inference Providers, atau API kompatibel OpenAI lain: Ollama, LM Studio, Groq), LLM
hanya boleh menulis ulang jawaban template. Dokumentasi: docs/03-llm.md. Hasilnya diperiksa:
  - setiap angka harus ada di konteks (jawaban template / fakta),
  - setiap nama entitas KG yang disebut harus ada di konteks.
Jika ada pelanggaran -> hasil LLM dibuang dan jawaban template dipakai.
"""

from __future__ import annotations

import re

import httpx

from .. import config
from .catalog import get_catalog

SYSTEM = (
    "Anda asisten konservasi satwa. Tulis ulang JAWABAN DRAF menjadi paragraf Bahasa Indonesia yang ringkas dan "
    "enak dibaca. ATURAN KERAS: gunakan HANYA informasi di JAWABAN DRAF dan FAKTA; jangan menambah angka, nama, "
    "tahun, atau klaim baru; jangan menghapus peringatan konflik data; pertahankan kode aturan (R1-R9)."
)


def enabled() -> bool:
    if config.LLM_PROVIDER in ("huggingface", "hf", "gemini"):
        return bool(config.LLM_MODEL and config.LLM_API_KEY)  # layanan cloud wajib key
    return config.LLM_PROVIDER == "openai_compat" and bool(config.LLM_BASE_URL and config.LLM_MODEL)


def _nums(text: str) -> set[str]:
    return {re.sub(r"[.,](?=\d{3}\b)", "", n) for n in re.findall(r"\d[\d.,]*\d|\d", text)}


def grounding_check(output: str, context: str) -> list[str]:
    problems = []
    ctx_nums = _nums(context)
    for n in _nums(output):
        if n not in ctx_nums:
            problems.append(f"angka tidak berdasar: {n}")
    low_out, low_ctx = output.lower(), context.lower()
    for e in get_catalog().entities.values():
        # Entitas dianggap ada di konteks bila SALAH SATU namanya (label, nama ilmiah,
        # atau search term KG seperti "TN Ujung Kulon") muncul di konteks; jadi LLM boleh
        # menulis kepanjangan dari singkatan, tapi tidak boleh memunculkan entitas baru.
        names = {n.lower() for n in {e.label, e.scientific, *e.terms} if n}
        if any(len(n) >= 5 and n in low_ctx for n in names):
            continue
        for name in {e.label, e.scientific} - {""}:
            if len(name) >= 5 and name.lower() in low_out:
                problems.append(f"entitas di luar konteks: {name}")
    return problems


def polish(question: str, draft: str, facts: list[dict]) -> tuple[str | None, dict]:
    info = {"used": True, "provider": config.LLM_PROVIDER, "model": config.LLM_MODEL, "grounded": False, "violations": []}
    fact_lines = "\n".join(f"- {f['s_label']} | {f['p_label']} | {f['o_label']}" for f in facts[:80])
    user = f"PERTANYAAN: {question}\n\nJAWABAN DRAF:\n{draft}\n\nFAKTA:\n{fact_lines}"
    try:
        body = {"model": config.LLM_MODEL, "temperature": 0, "max_tokens": 600,
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
        if config.LLM_REASONING:
            body["reasoning_effort"] = config.LLM_REASONING
        r = httpx.post(
            config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {},
            json=body,
            timeout=config.LLM_TIMEOUT,
        )
        r.raise_for_status()
        out = r.json()["choices"][0]["message"]["content"] or ""
        out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()  # model penalaran
        if not out:
            raise ValueError("respons LLM kosong")
    except Exception as exc:  # LLM mati -> tetap jawab dengan template
        info["error"] = str(exc)[:200]
        return None, info
    problems = grounding_check(out, draft + "\n" + fact_lines)
    info["violations"] = problems
    info["grounded"] = not problems
    info["raw_output"] = out
    return (out if not problems else None), info
