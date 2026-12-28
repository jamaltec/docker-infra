# Avaliar ao terminar no Jellyfin (beta)

Quando um episódio ou filme termina no Jellyfin, o Maratoma abre um pop-up para avaliar
(🎬 ABSOLUTE CINEMA, 🔥 Valeu cada minuto, 👍 Cumpriu seu papel, 😕 Deixou a desejar, 🗑️ Perdi meu tempo) e marcar a data.

> **Status:** beta pronto no código, **ainda não ligado no servidor**.
> Código no PR do Maratoma (branch `claude/jellyfin-avaliar` em `jamaltec/MaraToma`).

## Como funciona

```
TV (app Jellyfin) ──termina──▶ Jellyfin ──plugin Webhook──▶ Maratoma ──▶ pop-up no celular
                                                                  └──▶ aviso no Telegram (opcional)
```

1. O plugin oficial **Webhook** do Jellyfin manda o evento "Playback Stop" para
   `http://maratoma:8765/api/jellyfin/webhook` (os dois estão na rede `media`).
2. Se o vídeo foi até o fim (ou passou de 85%), o Maratoma acha o anime/série na sua lista
   e guarda uma avaliação pendente.
3. Ao abrir o Maratoma no celular, aparece "🍿 Acabou no Jellyfin". Se ele não achou qual é,
   pergunta numa lista.

**Por que não na TV:** o app do Jellyfin na LG (webOS) não deixa plugins abrirem janelas com
botões. Na TV dá, no máximo, um aviso de texto. Por isso o pop-up fica no celular.

## Ligar (quando for a hora)

Cada passo diz o que o comando faz. Nada aqui apaga dados.

1. **Criar o token** (uma senha só entre o Jellyfin e o Maratoma). No servidor:

   ```bash
   openssl rand -hex 24
   ```

   `openssl rand -hex 24` gera 48 letras e números aleatórios. Copie o resultado.

2. **Guardar o token fora do git.** Crie o arquivo de segredos do Maratoma:

   ```bash
   hx /srv/docker/env_files/maratoma.env
   ```

   Conteúdo (troque pelo token do passo 1):

   ```
   MARATOMA_JELLYFIN_TOKEN=cole_o_token_aqui
   # Opcional: aviso no Telegram (o mesmo bot do Uptime Kuma serve)
   # MARATOMA_TELEGRAM_BOT_TOKEN=
   # MARATOMA_TELEGRAM_CHAT_ID=
   ```

3. **Atualizar o Maratoma** com a versão nova: no Komodo, stack `maratoma`, **Deploy** com rebuild.
   O compose já lê `/srv/docker/env_files/maratoma.env` (se o arquivo não existir, nada muda).

4. **Instalar o plugin no Jellyfin:** Painel → Plugins → Catálogo → **Webhook** → Instalar.
   Reinicie o Jellyfin (Komodo → stack `jellyfin` → Restart).

5. **Configurar o plugin:** Painel → Plugins → Webhook → **Add Generic Destination**:

   | Campo | Valor |
   | --- | --- |
   | Webhook Name | `Maratoma` |
   | Webhook Url | `http://maratoma:8765/api/jellyfin/webhook` |
   | Notification Type | só **Playback Stop** |
   | User Filter | o seu usuário |
   | Item Type | **Episodes** e **Movies** |
   | Send All Properties (ignores template) | **ligado** |
   | Headers | Key `X-Maratoma-Token`, Value = o token do passo 1 |

   "Send All Properties" manda todos os campos; o Maratoma usa `ItemType`, `SeriesName`,
   `SeasonNumber`, `EpisodeNumber`, `Name`, `PlayedToCompletion`, `PlaybackPositionTicks`,
   `RunTimeTicks` e `ItemId`.

6. **Testar:** assista o finalzinho de um episódio na TV e abra o Maratoma no celular.
   Para ver se o aviso chegou: `docker logs maratoma --tail 20` (mostra a linha
   "Jellyfin: terminou ...").

## Se der errado

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| Log do Jellyfin com 401 | token diferente nos dois lados | conferir o header e o `maratoma.env` |
| Log com 503 | Maratoma sem token | conferir o passo 2 e fazer Deploy de novo |
| Pop-up com "Não achei na sua lista" | nome no Jellyfin diferente do Maratoma | escolher na lista; o anime precisa estar na sua lista |
| Nada acontece | parou antes de 85% ou plugin sem "Playback Stop" | assistir até os créditos; conferir o passo 5 |

## Próximos passos (ideias)

- Aviso de texto na TV ("Avalie no celular 📱") pela API de sessões do Jellyfin.
- Botões de avaliar direto no Telegram, sem abrir o app.
