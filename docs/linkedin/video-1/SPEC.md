# Vídeo 1 — "Um mês em 30 segundos"

GOAL:    quem assiste entende, sem som, que o bot registra gasto por texto, áudio e foto, avisa quando o orçamento estoura e mostra tudo no dashboard.
OUTPUT:  HyperFrames, 1920 x 1080, 30 fps.
TIME:    30 s = 900 frames. chat 0–18.2 · painel 18.2–25 · fim 25–30. Música entra depois (sem login HeyGen ainda); efeitos do pacote local.
LOOK:    chão #F2F1EC liso; tinta #141414; destaque roxo Telegram #7B6CD9 numa palavra por linha e no cartão final.
         Display: Inter 900, dia 280 px / -4%; frase 76 px / -3%. Chat: Roboto 30 px / 40 px de linha.
         Meio: Telegram Desktop escuro (painel #0E0E10, balão enviado #7B6CD9, balão do bot #212121, teclado inline #2B2B30), igual ao print do usuário.
         Sombra do painel do chat: 0 30 80 rgba(0,0,0,.25). Sem grão, sem vinheta.
OBJECTS: janela do chat do bot "Financeiro" (cabeçalho, chips de data, balões com hora e ✓✓, teclado ✅/✏️/❌, campo "Mensagem", clipe, microfone);
         cursor do mouse (64 px); foto de cupom fiscal (papel térmico branco, mono); gráfico de rosca real (gerado por `app/reports/charts.py`);
         navegador com o dashboard Streamlit reconstruído de `dashboard/app.py`.
TEXTOS:  todos os textos do bot vêm do código (handlers.py e branch cupom-e-link). Valores são ilustrativos e o cartão final diz isso.
MOTION:  entrada expo.out 0.35–0.5 s; câmera/flood power2.inOut 0.4 s; saída power3.in 0.25 s. Balões: escala 0.92→1 + opacidade em 0.25 s, origem no canto do rabinho.
         Dia: rolagem tipo caça-níquel 0.1 s por número. Frases: palavra por palavra blur 6→0 em 0.13 s, 0.07 s entre palavras.
SHOTS:
  0.0–1.5   dia 01 NOV · "Orçamento e contas fixas"; chat já mostra /orcamento e /recorrencia respondidos (frame 0 = capa). Digitação no campo a partir de 0.4.
  1.5–3.9   03 NOV · "Dois gastos, uma mensagem": "almoço 32 e 18 de uber" → "Confirma 2 lançamentos?" → clique ✅ → "Registrado (2 lançamentos)."
  3.9–7.6   12 NOV · "Áudio vira lançamento": microfone gravando → balão de voz → "🎙️ Transcrição" → ✅ → "Registrado."
  7.6–10.8  21 NOV · "Foto do cupom, lida por OCR": clipe → foto do cupom → "🧾 Cupom lido" → ✅ → "Registrado."
  10.8–14.3 28 NOV · "Estourou? Ele avisa": "ifood 64" → ✅ → "🚨 Alimentação: 104% do orçamento"; chão vira #E5484D por 1.5 s (impacto grave).
  14.3–18.2 30 NOV · "Fechou o mês": "/resumo" → texto do resumo → foto da rosca, que cresce e vira o mundo (objeto vira mundo).
  18.2–25   painel: a rosca pousa no navegador; URL com token mascarado + "O link expira em 15 minutos."; métricas, gráficos e tabela montam; câmera empurra até "Variação".
  25–30     fim: flood roxo; "Finance-App" letra a letra; linha, stack, "213 testes · TDD · CI", github; segura 2.5 s.
BANNED:  vazio escuro como chão; glow/partículas; gradiente roxo decorativo; tudo centralizado; tudo subindo com fade; três cards; logo no canto; títulos que se movem depois de pousar.
QA:      0 (capa legível), 3.3 (clique ✅), 5.0 (gravando), 9.6 (cupom lido), 13.0 (alerta vermelho), 17.9 (rosca crescendo), 21.5 (painel), 28 (fim).
