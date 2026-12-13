# Nomes internos: passo a passo para ligar

Tempo total: **cerca de 45 minutos**. Faça na ordem. Cada passo diz como conferir.

Resultado: `https://radarr.jamaltec.com`, `https://painel.jamaltec.com` e os outros
(lista em `SERVIDOR.md`, seção "Acesso externo") abrem com cadeado verde, em casa e pelo NetBird.
Jellyfin (`jamidia`) e Seerr continuam públicos.

## 1. Token da Cloudflare (5 min)

1. Cloudflare > ícone do perfil > **My Profile** > **API Tokens** > **Create Token**.
2. Modelo **Edit zone DNS** > Zone Resources: **Include > Specific zone > jamaltec.com** > Continue > Create.
3. Copie o token (ele só aparece uma vez). Guarde para o passo 3.

## 2. DNS na Cloudflare (5 min)

Em **jamaltec.com > DNS > Records**:

1. **Apague** os registros `radarr`, `sonarr`, `prowlarr` e `qbit` (hoje apontam para o Traefik remoto, ou seja, internet).
2. **Não mexa** em `jamidia` e `seerr`.
3. **Add record**: tipo `A`, nome `*`, IPv4 `192.168.0.45`, **Proxy status desligado (nuvem cinza)**. Save.

Conferir no PC de casa (PowerShell): `nslookup radarr.jamaltec.com` tem que responder `192.168.0.45`.
Se não responder, o roteador pode estar bloqueando respostas com IP de casa ("DNS rebind protection"); me avise.

## 3. Preparar o servidor (10 min)

Por SSH (`ssh jamal@192.168.0.45`):

```bash
# 1) Ver se as portas 80 e 443 estão livres (não pode aparecer nada)
sudo ss -tlnp | grep -E ':(80|443) '

# 2) Pasta e arquivo do certificado. chmod 600 = só o dono lê (o Traefik exige)
mkdir -p /srv/docker/volumes/traefik
touch /srv/docker/volumes/traefik/acme.json
chmod 600 /srv/docker/volumes/traefik/acme.json

# 3) Arquivo com o token (abre o editor; cole a linha abaixo e salve)
hx /srv/docker/env_files/traefik.env
#    CF_DNS_API_TOKEN=cole-o-token-aqui

# 4) Homepage aceitar o nome novo: acrescente ,painel.jamaltec.com no fim da linha
hx /srv/docker/env_files/homepage.env
#    HOMEPAGE_ALLOWED_HOSTS=192.168.0.45:3000,painel.jamaltec.com

# 5) Baixar este repositório atualizado
cd /srv/docker/docker-infra && git pull
```

## 4. Deploy no Komodo (15 min). A ordem importa

1. **traefik-kop** primeiro. (Jellyfin e Seerr públicos ficam fora do ar por 1 a 2 minutos até o passo 3.)
2. Crie a stack nova **traefik** (pasta `stacks/compose/traefik`, igual às outras) e faça o deploy.
   Nos logs, espere a linha com `*.jamaltec.com` sem erro (até 2 minutos). Erro com "403" ou "token" = token errado.
3. Deploy de **jellyfin** e **seerr**. Conferir pelo 4G do celular: `https://jamidia.jamaltec.com` abre.
4. Deploy de **radarr**, **sonarr**, **prowlarr**, **qbittorrent**, **bazarr**, **homepage** e **maratoma**.

Conferir em casa: `https://traefik.jamaltec.com` abre o painel do Traefik com cadeado. Depois `https://radarr.jamaltec.com`.
Conferir pelo 4G (sem NetBird): `https://radarr.jamaltec.com` **não** abre. É o esperado.

## 5. NetBird: nomes funcionando fora de casa (5 min)

No painel do NetBird (app.netbird.io):

1. **Networks** > **Add Network**, nome `casa`.
2. **Add Resource**: endereço `192.168.0.45/32`.
3. **Add Routing Peer**: escolha o JamalServer.
4. Na política de acesso, libere o grupo dos seus aparelhos (por exemplo `All`).

Conferir no celular, fora de casa, com o NetBird ligado: `https://radarr.jamaltec.com` abre.
Limite: numa rede de fora que também use `192.168.0.x` (comum em roteador), pode falhar. Nesse caso use o NetBird com o IP `100.x` do servidor.

## 6. Trocar a chave do Radarr que vazou (5 min)

1. `https://radarr.jamaltec.com` > **Settings > General > API Key** > botão de gerar nova > Save.
2. Cole a chave nova em: Prowlarr (Settings > Apps > Radarr), Seerr (Settings > Radarr), Bazarr (Settings > Radarr)
   e `HOMEPAGE_VAR_RADARR_KEY` em `/srv/docker/env_files/homepage.env` (depois redeploy do homepage).

## Se algo der errado

- Voltar ao que era antes: no Komodo, faça deploy das stacks usando o commit anterior (`git checkout 5eb3d1f` em `/srv/docker/docker-infra`) e pare a stack `traefik`.
  Recrie na Cloudflare os registros apagados no passo 2.
- Os endereços com IP e porta (`http://192.168.0.45:7878` etc.) continuam funcionando o tempo todo.
