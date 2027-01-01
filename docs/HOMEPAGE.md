# Homepage: painel do servidor

A primeira instalação (mais abaixo) é feita **depois** do `docs/NOMES-INTERNOS.md` (os links da Homepage usam os nomes `*.jamaltec.com`).

## Aplicar o painel v3 (cerca de 10 min)

O painel anterior (v2) continua guardado em `stacks/compose/homepage/config`, sem nenhuma mudança.
A v3 fica ao lado, em `config-v3`.

1. No GitHub, faça o merge do pull request. Pelo fluxo deste repositório, o merge sozinho não muda o servidor: o painel só troca no deploy.
2. No servidor (`ssh jamal@192.168.0.45`), baixe os arquivos **antes** do deploy:

   ```bash
   # entra na pasta do repositório e mostra se há mudanças feitas só no servidor
   cd /srv/docker/docker-infra && git status --short

   # baixa a versão nova
   git pull

   # cria a pasta onde fica o histórico dos gráficos
   mkdir -p /srv/docker/volumes/homepage/coletor
   ```

   Se o `git status` listar arquivos com `M`, ou o `git pull` der erro, pare e resolva isso antes.
   Se o deploy reclamar que `config-v3` não existe, faltou o `git pull`.
3. No Komodo, abra a stack **homepage** e faça o **Deploy**.

### Conferir se está rodando

1. `docker ps --filter name=homepage` mostra 3 contêineres: `homepage`, `homepage-dockerproxy` e `homepage-coletor`.
2. `docker logs homepage-coletor` mostra `coletor no ar` e, depois, `pastas medidas`.
3. `https://painel.jamaltec.com` abre a tela de entrada; **Entrar** leva à aba Inicial com processador, memória e temperatura.
   Se aparecer o visual antigo, recarregue com Ctrl+F5.

Os gráficos começam vazios e ganham um ponto por minuto. O que não tiver leitura aparece como "sem dados".

### Voltar para o painel anterior (2 min)

1. No Komodo, stack **homepage** > **Environment**, escreva `PAINEL=config`.
2. **Deploy**.

Para retornar à v3, apague essa linha e faça o deploy de novo.

## Onde editar a v3

Tudo em `stacks/compose/homepage/`. Depois de mudar: `git pull` no servidor e Ctrl+F5 no navegador.

| Quero mudar | Arquivo |
| --- | --- |
| Nome da saudação, letreiro, tela de entrada, fundo, nome e cor das pastas | `config-v3/custom.js`, bloco **AJUSTE AQUI** no começo |
| Cores, tamanhos e letras | `config-v3/custom.css` |
| Abas e em qual delas fica cada bloco | `config-v3/settings.yaml` |
| Serviços, links e cartões | `config-v3/services.yaml` |
| Quais discos aparecem | `compose.yaml`, linha `DISCOS` (pede deploy) |
| Como o servidor é medido | `coletor/coletor.py` (depois do `git pull`, `docker restart homepage-coletor`) |

### Regra: o topo e o logo do painel não mudam

Decisão do dono em 29/12/2026. A faixa do topo fica como está até ele pedir: saudação, data e hora,
contador "Estamos operando há" e letreiro vermelho com o ícone. O logo acima do menu lateral entra na
mesma regra; o menu, não. Mudanças gerais de letra, tamanho,
cor ou espaço também não se aplicam a eles (em `custom.css`: `#widgets-wrap::before`,
`#information-widgets-right`, `#recado`, `#letreiro` e `#tabs::before`).

## De onde vêm os números da aba Inicial

| Bloco | Fonte |
| --- | --- |
| Processador, memória, temperatura, último reset, gráficos | contêiner `homepage-coletor` |
| Espaço por pasta | `homepage-coletor`, medido a cada 6 h |
| Armazenamento e saúde dos discos | `homepage-coletor` e Scrutiny |
| Downloads e peers | qBittorrent |
| Pendências | issues abertas em `jamaltec/docker-infra` |
| "Estamos operando há" e anéis do topo | Glances |
| "Nosso recorde atual é de" | `homepage-coletor`, guardado em `/srv/docker/volumes/homepage/coletor/recorde.json` |

### Recorde de dias online

É o maior tempo que o servidor ficou ligado sem reiniciar. Começa pelo tempo ligado atual e sobe sozinho.
Para informar um recorde mais antigo e maior: no Komodo, stack **homepage** > **Environment**, escreva
`RECORDE_DIAS=42` (só o número de dias) e faça o **Deploy**. Deixe a linha lá: ela só vale enquanto for maior que o medido.

---

# Guia da primeira instalação (painel v2)

## Como o painel v2 funciona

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

# 2) Baixar este repositório atualizado
cd /srv/docker/docker-infra && git pull

# 3) Aviso do Scrutiny no Telegram: copia o script e abre o editor (cole as linhas e salve)
cp stacks/compose/scrutiny/avisos/avisar.pl /srv/docker/volumes/scrutiny/config/
hx /srv/docker/env_files/scrutiny.env
#    SCRUTINY_NOTIFY_URLS=script:///opt/scrutiny/config/avisar.pl
#    AVISO_TELEGRAM=telegram://TOKEN@telegram?chats=CHATID
```

## 3. Deploy no Komodo (10 min)

Crie as 3 stacks novas (pastas `stacks/compose/glances`, `scrutiny` e `uptime-kuma`, igual às outras) e faça o deploy.

Conferir:
1. `https://uptime.jamaltec.com` abre e pede para criar usuário e senha. Crie.
2. `https://scrutiny.jamaltec.com` mostra os discos (o primeiro exame pode levar alguns minutos).
   O HD externo USB pode ficar "desconhecido": alguns adaptadores USB escondem o SMART.

## 4. Configurar o Uptime Kuma (15 min)

1. **Settings > Notifications > Setup Notification** > tipo **Telegram** > cole o token e o Chat ID >
   marque **Default enabled** e **Apply on all existing monitors** > ligue o modelo de mensagem próprio, formato **HTML**, e cole
   `stacks/compose/uptime-kuma/avisos/telegram.liquid` > **Test** > Save.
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
   | Jellyfin público | `https://jamidia.jamaltec.com/health` (testa o caminho pela internet; **5 tentativas**, para não avisar piscadas da internet) |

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
- "sem dados" na aba Inicial: veja `docker logs homepage-coletor`. No bloco do qBittorrent, confira usuário e senha em `homepage.env`.
- Cartão **Rede** vazio na aba Hardware: a placa de rede pode ter outro nome. Rode `ip -br link` e troque `eno1` em `services.yaml`.
