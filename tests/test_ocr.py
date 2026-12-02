"""Testes de app/core/ocr.py — mockando pytesseract, sem depender do binário real."""
from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock, patch

import pytest

from app.core.ocr import OcrIndisponivelError, extrair_texto_cupom


def _mock_pytesseract_pillow(monkeypatch, image_to_string_return=None, side_effect=None):
    """Injeta módulos fake `pytesseract` e `PIL` no sys.modules."""
    pytesseract_mod = types.ModuleType("pytesseract")

    class TesseractNotFoundError(Exception):
        pass

    pytesseract_mod.TesseractNotFoundError = TesseractNotFoundError
    if side_effect is not None:
        pytesseract_mod.image_to_string = MagicMock(side_effect=side_effect)
    else:
        pytesseract_mod.image_to_string = MagicMock(return_value=image_to_string_return)

    pil_mod = types.ModuleType("PIL")
    image_mod = types.ModuleType("PIL.Image")
    image_mod.open = MagicMock(return_value=MagicMock())
    pil_mod.Image = image_mod

    monkeypatch.setitem(sys.modules, "pytesseract", pytesseract_mod)
    monkeypatch.setitem(sys.modules, "PIL", pil_mod)
    monkeypatch.setitem(sys.modules, "PIL.Image", image_mod)
    return pytesseract_mod


def test_extrai_texto_cupom_com_sucesso(monkeypatch, tmp_path):
    imagem = tmp_path / "cupom.png"
    imagem.write_bytes(b"fake-image-bytes")

    mod = _mock_pytesseract_pillow(
        monkeypatch, image_to_string_return="MERCADO XYZ\nTOTAL R$ 45,90"
    )

    texto = extrair_texto_cupom(str(imagem))

    assert texto == "MERCADO XYZ\nTOTAL R$ 45,90"
    assert mod.image_to_string.call_args.kwargs["lang"] == "por"


def test_extrai_texto_cupom_arquivo_inexistente():
    with pytest.raises(FileNotFoundError):
        extrair_texto_cupom("caminho/que/nao/existe.png")


def test_extrai_texto_cupom_tesseract_nao_instalado(monkeypatch, tmp_path):
    imagem = tmp_path / "cupom.png"
    imagem.write_bytes(b"fake-image-bytes")

    pytesseract_mod = _mock_pytesseract_pillow(monkeypatch)
    pytesseract_mod.image_to_string = MagicMock(
        side_effect=pytesseract_mod.TesseractNotFoundError("tesseract not found")
    )

    with pytest.raises(OcrIndisponivelError):
        extrair_texto_cupom(str(imagem))


def test_extrai_texto_cupom_dependencia_nao_instalada(monkeypatch, tmp_path):
    imagem = tmp_path / "cupom.png"
    imagem.write_bytes(b"fake-image-bytes")

    monkeypatch.setitem(sys.modules, "pytesseract", None)

    with pytest.raises(OcrIndisponivelError):
        extrair_texto_cupom(str(imagem))
