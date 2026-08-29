"""Testes de contrato do módulo de transcrição de áudio — FERRAMENTAS.md §6.

Nenhum client Groq real nem modelo faster-whisper real é carregado: ambos são
mocks injetados nas funções de transcrição.
"""
from __future__ import annotations

from unittest.mock import MagicMock, mock_open, patch

from app.core.stt import get_stt_backend, transcrever_groq, transcrever_local


def test_transcrever_groq_usa_client_mockado_e_propaga_texto():
    client = MagicMock()
    client.audio.transcriptions.create.return_value = MagicMock(text="gastei 50 no mercado")

    with patch("builtins.open", mock_open(read_data=b"audio-bytes")):
        texto = transcrever_groq("audio.ogg", client)

    assert texto == "gastei 50 no mercado"
    client.audio.transcriptions.create.assert_called_once()
    _, kwargs = client.audio.transcriptions.create.call_args
    assert kwargs["model"] == "whisper-large-v3-turbo"
    assert kwargs["language"] == "pt"


def test_transcrever_local_usa_model_mockado_e_junta_segmentos():
    modelo = MagicMock()
    segmento1 = MagicMock(text="gastei 50")
    segmento2 = MagicMock(text="no mercado")
    modelo.transcribe.return_value = ([segmento1, segmento2], MagicMock())

    texto = transcrever_local("audio.ogg", modelo)

    assert texto == "gastei 50 no mercado"
    modelo.transcribe.assert_called_once_with("audio.ogg", language="pt")


def test_get_stt_backend_escolhe_groq():
    backend = get_stt_backend("groq")
    assert backend is transcrever_groq


def test_get_stt_backend_escolhe_local():
    backend = get_stt_backend("local")
    assert backend is transcrever_local


def test_get_stt_backend_invalido_levanta_erro():
    import pytest

    with pytest.raises(ValueError):
        get_stt_backend("desconhecido")
