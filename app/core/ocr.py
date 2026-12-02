"""OCR de cupom fiscal — extrai texto bruto de uma imagem via Tesseract.

Usa `pytesseract` (wrapper do Tesseract OCR). Se o binário do Tesseract não
estiver instalado no sistema, levanta um `RuntimeError` com mensagem clara
em vez de deixar vazar a exceção interna do pytesseract.
"""
from __future__ import annotations


class OcrIndisponivelError(RuntimeError):
    """Levantado quando o Tesseract OCR não está instalado/acessível no sistema."""


def extrair_texto_cupom(caminho_imagem: str) -> str:
    """Extrai o texto bruto de uma imagem de cupom fiscal via OCR.

    Args:
        caminho_imagem: caminho local para o arquivo de imagem do cupom.

    Returns:
        Texto extraído da imagem (pode ser vazio se a imagem não tiver texto legível).

    Raises:
        OcrIndisponivelError: se o Tesseract não estiver instalado no sistema.
        FileNotFoundError: se `caminho_imagem` não existir.
    """
    import os

    if not os.path.exists(caminho_imagem):
        raise FileNotFoundError(f"Imagem não encontrada: {caminho_imagem}")

    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise OcrIndisponivelError(
            "Dependências de OCR não instaladas. Instale com: "
            "pip install pytesseract pillow"
        ) from exc

    try:
        imagem = Image.open(caminho_imagem)
        texto = pytesseract.image_to_string(imagem, lang="por")
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrIndisponivelError(
            "Tesseract OCR não está instalado no sistema. "
            "Instale via https://github.com/tesseract-ocr/tesseract "
            "(Windows: choco install tesseract / apt: apt-get install tesseract-ocr)."
        ) from exc

    return texto
