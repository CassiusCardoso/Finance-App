# Vídeos dos projetos do LinkedIn — roteiros

Dois vídeos com o mesmo visual (série): **Assistente financeira (Telegram)** e **Agente de IA (Discord)**.
1920×1080, 30 fps, ~25–35 s cada, sem narração, com música e efeitos. Capa PNG exportada do primeiro frame.

## A — "Uma mensagem, do início ao fim" (recomendado)

Recrutador entende o projeto inteiro seguindo uma única mensagem real.

- **Device/forma:** um objeto atravessa o sistema · cadeia objeto-a-objeto (cada cena termina no que abre a próxima).
- **Primeiros 2 s:** a foto de um cupom fiscal cai no chat do Telegram; o bot responde com o gasto já registrado.
- **Beats (finanças):** cupom no chat → OCR lê o valor → parser (regex; LLM só no fallback) → linha no Postgres → barra cresce no dashboard → alerta de orçamento → cartão final (nome, stack, 143 testes, GitHub).
- **Beats (Discord):** pergunta sobre política interna → passos do agente ReAct (tool calls) → trechos recuperados do ChromaDB → resposta com fonte no Discord → evento do GitHub aparece no dashboard ao vivo → cartão final (290 testes).
- **Visual:** fundo claro, tipografia grotesca grande, UI real ampliada; cor de destaque única por projeto (verde Telegram / roxo Discord).
- **Som:** batida eletrônica leve; "pop" a cada mensagem, clique a cada etapa.

## B — "Antes e depois"

- **Device/forma:** vida antes e depois · tela dividida que colapsa em uma.
- **Primeiros 2 s:** planilha com dezenas de linhas digitadas à mão e uma pilha de cupons.
- **Beats:** jeito antigo travando → uma mensagem de áudio → tudo registrado → dashboard → cartão final.
- **Visual:** lado antigo cinza e bagunçado, lado novo limpo e calmo.
- **Som:** ruído/teclado no antes, música abre no depois.

## C — "A arquitetura é a explicação" (ousada)

- **Device/forma:** o objeto é a explicação · voo por um único mundo (diagrama de arquitetura em escala grande).
- **Primeiros 2 s:** zoom saindo de um log real de `pytest` com "143 passed" até revelar o diagrama.
- **Beats:** câmera percorre Telegram → FastAPI → parser/LLM → Postgres (RLS) → MCP → dashboard; cada parada mostra a peça real → cartão final.
- **Visual:** fundo escuro técnico, tipografia mono nos rótulos, linhas que se desenham.
- **Som:** sintetizador, cortes na batida.
