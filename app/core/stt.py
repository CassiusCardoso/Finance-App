"""Transcrição de áudio — ARQUITETURA.md §7, FERRAMENTAS.md §6.

Duas implementações atrás da mesma interface `transcrever(caminho_audio) -> str`:
- `transcrever_groq`: nuvem, rápido, usa o SDK da Groq (whisper-large-v3-turbo).
- `transcrever_local`: local, grátis, usa faster-whisper (modelo `small`).

`get_stt_backend()` escolhe a implementação conforme `Settings.STT_BACKEND`
(env var STT_BACKEND=groq|local). Os clients/modelos são sempre injetados
pelo chamador — nunca instanciados aqui — para manter os testes livres de
qualquer chamada real de API ou carregamento de modelo pesado.
"""
from __future__ import annotations

from typing import Any, Callable


def transcrever_groq(caminho_audio: str, client: Any) -> str:
    """Transcreve `caminho_audio` usando um client Groq injetado."""
    with open(caminho_audio, "rb") as f:
        resposta = client.audio.transcriptions.create(
            file=(caminho_audio, f.read()),
            model="whisper-large-v3-turbo",
            language="pt",
        )
    return resposta.text


def transcrever_local(caminho_audio: str, model: Any) -> str:
    """Transcreve `caminho_audio` usando um modelo faster-whisper injetado."""
    segments, _ = model.transcribe(caminho_audio, language="pt")
    return " ".join(segment.text for segment in segments)


def get_stt_backend(stt_backend: str) -> Callable[..., str]:
    """Retorna a função de transcrição correspondente a `stt_backend` ('groq'|'local')."""
    if stt_backend == "local":
        return transcrever_local
    if stt_backend == "groq":
        return transcrever_groq
    raise ValueError(f"STT_BACKEND desconhecido: {stt_backend!r}")


__all__ = ["transcrever_groq", "transcrever_local", "get_stt_backend"]
