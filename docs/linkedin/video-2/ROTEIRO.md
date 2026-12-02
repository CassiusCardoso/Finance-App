# Vídeo 2 — "Por dentro do Finance-App" (narrado)

Voz: ElevenLabs "Angel - Warm & Soothing" (pt-BR, feminina, calma), modelo eleven_v4.

## Narração

Anotar um gasto deveria levar dois segundos.
É isso que o Finance App faz: uma assistente financeira que mora no Telegram.
Você manda um texto, um áudio, ou a foto do cupom.
Primeiro, um parser com expressões regulares tenta entender a mensagem.
Só quando ele não consegue, o Claude entra, com tool use, e a resposta é validada pelo Pydantic.
O áudio vira texto com o Whisper. O cupom vira texto com OCR.
Nada é salvo sem a sua confirmação. Os dados ficam num Postgres, protegidos por Row Level Security.
Se o orçamento estoura, ela avisa na hora.
~~E, com um servidor MCP, outros assistentes de IA também consultam e registram seus gastos.~~ (cortada na edição: o servidor MCP ainda não funciona — as tools levantam NotImplementedError)
Por trás disso: duzentos e treze testes escritos com TDD, CI no GitHub Actions e deploy com Docker.
Finance App. O código está no GitHub.

## Cenas (a voz é o relógio)

1. Gancho — "2 segundos" gigante; um balão do Telegram aparece.
2. Entradas — texto, áudio e foto chegam como balões em sequência.
3. Parser — a mensagem entra na máquina; a regex acende "32" e "uber"; ✓.
4. Fallback — uma frase difícil faz a regex falhar (✕); o Claude devolve o JSON do `Lancamento`, carimbado "Pydantic".
5. Whisper e OCR — onda vira texto; cupom vira linhas.
6. Confirmação e banco — ✅ Confirmar; a linha cai na tabela; cadeado "RLS".
7. Alerta — 🚨 104% (a parte do MCP saiu do vídeo).
8. Prova — `pytest` → "213 passed"; checks verdes; `docker build`.
9. Fim — cartão do Finance-App (mesmo do vídeo 1).
