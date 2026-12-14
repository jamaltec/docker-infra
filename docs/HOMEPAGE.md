# Homepage: passo a passo para ligar

Fazer **depois** do `docs/NOMES-INTERNOS.md` (os links da Homepage usam os nomes `*.jamaltec.com`).
Tempo total: **cerca de 1 hora**. Faça na ordem.

## Como o painel funciona

- Um endereço só, duas abas. O grupo **Avisos** aparece nas duas.
  - `https://painel.jamaltec.com/#resumo`: cabe na **telinha 1920×480** (avisos + o que está acontecendo agora).
  - `https://painel.jamaltec.com/#completo`: **monitor de 24" 1920×1080** ou tablet (tudo, com gráficos e discos).
- Barra do topo: CPU, memória, temperatura, uptime e espaço do pool (vêm do Glances).
- Avisos: serviço fora do ar (Uptime Kuma), saúde dos discos (Scrutiny), stacks com problema (Komodo), avisos do Radarr e do Sonarr.
- Avisos no celular: **Telegram** (Uptime Kuma e Scrutiny mandam mensagem).

## 1. Bot do Telegram (5 min)

1. No Telegram, abra o **@BotFather** > `/newbot` > escolha um nome (ex.: `JamalServer`) e um usuário terminado em `bot`.
2. Ele responde com o **token** (algo como `123456:ABC...`). Guarde.
3. Mande qualquer mensagem para o seu bot novo.
4. Descubra seu **Chat ID**: abra no navegador `https://api.telegram.org/botTOKEN/getUpdates` (troque TOKEN) e procure `"chat":{"id":` . O número é o Chat ID.

Token e Chat ID **não** entram no GitHub (repositório público).

## 2. Preparar o servidor (10 min)

Por SSH (`ssh jamal@192.168.0.45`):

```bash
# 1) Pastas de dados das stacks novas
mkdir -p /srv/docker/volumes/uptime-kuma
mkdir -p /srv/docker/volumes/scrutiny/config /srv/docker/volumes/scrutiny/influxdb

# 2) Aviso do Scrutiny no Telegram (abre o editor; cole a linha e salve)
hx /srv/docker/env_files/scrutiny.env
#    SCRUTINY_NOTIFY_URLS=telegram://TOKEN@telegram?chats=CHATID

# 3) Baixar este repositório atualizado
cd /srv/docker/docker-infra && git pull
```

## 3. Deploy no Komodo (10 min)

Crie as 3 stacks novas (pastas `stacks/compose/glances`, `scrutiny` e `uptime-kuma`, igual às outras) e faça o deploy.

Conferir:
1. `https://uptime.jamaltec.com` abre e pede para criar usuário e senha. Crie.
2. `https://scrutiny.jamaltec.com` mostra os discos (o primeiro exame pode levar alguns minutos).
   O HD externo USB pode ficar "desconhecido": alguns adaptadores USB escondem o SMART.

## 4. Configurar o Uptime Kuma (15 min)

1. **Settings > Notifications > Setup Notification** > tipo **Telegram** > cole o token e o Chat ID >
   marque **Default enabled** e **Apply on all existing monitors** > **Test** > Save.
2. **Add New Monitor**, tipo **HTTP(s)**, intervalo 60 s, um para cada:

   | Nome | URL |
   | --- | --- |
   | Jellyfin | `http://jellyfin:8096/health` |
   | Seerr | `http://seerr:5055` |
   | Radarr | `http://radarr:7878/ping` |
   | Sonarr | `http://sonarr:8989/ping` |
   | Prowlarr | `http://prowlarr:9696/ping` |
   | Bazarr | `http://bazarr:6767` |
   | qBittorrent | `http://qbittorrent:8080` |
   | MaraToma | `http://maratoma:8765` |
   | Jellyfin público | `https://jamidia.jamaltec.com/health` (testa o caminho pela internet) |

3. **Status Pages > New Status Page**: nome `Servidor`, slug **`servidor`** > adicione todos os monitores > Save.
   A Homepage lê essa página.

## 5. Chaves da Homepage (10 min)

Em `/srv/docker/env_files/homepage.env` (modelo: `stacks/compose/homepage/homepage.env.example`):

1. Confira que `HOMEPAGE_ALLOWED_HOSTS` tem `painel.jamaltec.com`.
2. Preencha as chaves que faltam. A do Komodo: Komodo > **Settings > API Keys > New** > copie key e secret
   para `HOMEPAGE_VAR_KOMODO_KEY` e `HOMEPAGE_VAR_KOMODO_SECRET`.
3. Deploy da stack **homepage** no Komodo.

Conferir: `https://painel.jamaltec.com/#completo` no PC. Card com erro = chave errada ou serviço parado.

## 6. Telas (10 min)

- **Monitor de 24"**: abra `https://painel.jamaltec.com/#completo` e aperte F11 (tela cheia).
- **Tablet**: no Fully Kiosk, use o mesmo endereço `#completo` quando não estiver como painel de sensores.
- **Telinha 1920×480 do servidor**: navegador em modo quiosque abrindo sozinho no login.
  Crie `~/.config/autostart/painel.desktop` com:
  ```
  [Desktop Entry]
  Type=Application
  Name=Painel
  Exec=firefox --kiosk https://painel.jamaltec.com/#resumo
  ```
  Reinicie a sessão. Para sair do quiosque: Alt+F4.

## Se algo der errado

- Card da barra do topo com erro: veja se a stack **glances** está rodando (`http://192.168.0.45:61208/api/4/cpu` deve responder).
- Temperatura vazia: o nome do sensor pode ser outro. Abra `http://192.168.0.45:61208/api/4/sensors`, ache o da CPU
  e troque `Package id 0` em `homepage/config/services.yaml`.
- Telinha cortando embaixo: dá para tirar um card do grupo **Agora** ou mover um aviso para a aba Completo.
