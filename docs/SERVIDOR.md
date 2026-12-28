# JamalServer: ficha do servidor

Referência única do servidor de casa: peças, discos, rede, serviços e configurações feitas.
Atualizada em 22/12/2026. Ao mudar algo no servidor, atualize esta ficha no mesmo commit.

> Este repositório é **público**. Aqui não entram senhas, chaves de API nem tokens.
> Eles ficam em `/srv/docker/env_files/` no servidor, fora do git.

## Resumo

| Item | Valor |
| --- | --- |
| Nome | `JamalServer` |
| Sistema | Ubuntu 24.04 Desktop (GNOME, Wayland) |
| Usuário | `jamal` (UID 1000, GID 1000) |
| IP na rede de casa | `192.168.0.45` (placa `eno1`, cabeada) |
| Acesso SSH | `ssh jamal@JamalServer.local` ou `ssh jamal@192.168.0.45` |
| Gerenciador de containers | Komodo, com os composes deste repositório |
| Editor padrão | Helix (`hx`) |

## Hardware

| Peça | Detalhe | Observação |
| --- | --- | --- |
| CPU | Intel Core i5-4590 (4 núcleos, Haswell) | GPU integrada Intel HD 4600 |
| RAM | **a conferir** (`free -h`) | |
| SSD | 120 GB (`sdb`) | Sistema, Docker e configurações |
| HD 1 | 500 GB SATA (`sda`) | Pool de mídia |
| HD 2 | 500 GB SATA (`sdc`) | Pool de mídia |
| HD externo | WD Elements SE 1 TB, USB (`sdd`) | Fora do pool; uso a definir |
| Fonte | **modelo e potência a conferir** (etiqueta lateral) | Possível troca |
| Tela | Barra LCD 8,8" 1920×480, HDMI | Alimentar por fonte 5 V externa, não pela USB da placa-mãe |

**Sobre a GPU integrada:** a HD 4600 (Haswell) acelera H.264, mas **não decodifica HEVC 10-bit** por hardware.
Animes em HEVC 10-bit sempre convertem pela CPU, e isso causou o erro "Tempo limite excedido" no Jellyfin.

As letras `sda`, `sdb`... podem mudar entre boots. O que identifica cada disco é o UUID abaixo.

## Armazenamento

| Disco | Partição | Sistema de arquivos | Rótulo | UUID | Montado em |
| --- | --- | --- | --- | --- | --- |
| SSD | `sdb1` | vfat | | `14B5-44B5` | `/boot/efi` |
| SSD | `sdb2` | ext4 | | `134b884d-7463-4b6b-8daa-07824aa530b9` | `/` |
| HD 1 | `sda1` | ext4 | `hdd5002` | `0abe684e-91f7-4870-8e9f-a9fd3192e51a` | `/mnt/disco1` |
| HD 2 | `sdc1` | ext4 | `hdd5001` | `4ebd8d6a-b868-4948-8d76-6123d6677cce` | `/mnt/disco2` |
| HD externo | `sdd1` | ext4 | `disco3` | `25372ce7-b682-43ba-9be0-0efd9aa15436` | `/mnt/disco3` |

### Pool de mídia (mergerfs)

- `/srv/midia` junta `/mnt/disco1` e `/mnt/disco2` (cerca de 915 GB; 457 GB usados em 14/11/2026).
- Arquivo novo vai para o disco com mais espaço livre (`category.create=mfs`), deixando 20 GB livres em cada um (`minfreespace=20G`).
- Se um HD morrer, perde-se só o que estava nele. **Não há paridade nem backup da mídia.**
- Pastas: `filmes`, `series`, `animes`, `livros`, `downloads`.
- Os containers enxergam o pool como `/media` (por exemplo, `/media/filmes`).

Linhas do `/etc/fstab` (versão planejada; conferir com `cat /etc/fstab`):

```
UUID=0abe684e-91f7-4870-8e9f-a9fd3192e51a  /mnt/disco1  ext4  defaults,nofail,x-systemd.device-timeout=30  0 2
UUID=4ebd8d6a-b868-4948-8d76-6123d6677cce  /mnt/disco2  ext4  defaults,nofail,x-systemd.device-timeout=30  0 2
UUID=25372ce7-b682-43ba-9be0-0efd9aa15436  /mnt/disco3  ext4  defaults,nofail,x-systemd.device-timeout=30  0 2
/mnt/disco1:/mnt/disco2  /srv/midia  fuse.mergerfs  defaults,allow_other,cache.files=off,dropcacheonclose=true,category.create=mfs,moveonenospc=true,minfreespace=20G,fsname=mergerfs,nofail,x-systemd.requires-mounts-for=/mnt/disco1,x-systemd.requires-mounts-for=/mnt/disco2  0 0
```

Proteções:

- `chattr +i` nas pastas vazias `/mnt/disco1`, `/mnt/disco2` e `/mnt/disco3`: se um disco não montar, nada é gravado no SSD por engano.
- O Docker espera o pool montar (`RequiresMountsFor=/srv/midia` em `/etc/systemd/system/docker.service.d/override.conf`).
- Reserva de 5% do ext4 zerada nos HDs (`tune2fs -m 0`).

### Pastas do Docker (no SSD)

```
/srv/docker/
├── docker-infra/      este repositório (clonado no servidor)
│   └── stacks/compose/<app>/compose.yaml
├── env_files/         senhas e chaves de cada app (fora do git)
├── secrets/
└── volumes/<app>/     configuração e banco de cada app
```

## Serviços

Todos na rede Docker externa `media` (criada com `docker network create media`), em que um container chama o outro pelo nome.

| Serviço | Porta | Endereço na rede `media` | Função | Dados em |
| --- | --- | --- | --- | --- |
| Jellyfin | 8096 (e 7359/udp) | `http://jellyfin:8096` | Assistir | `volumes/jellyfin` |
| Seerr | 5055 | `http://seerr:5055` | Pedir filmes e séries | `volumes/seerr` |
| Radarr | 7878 | `http://radarr:7878` | Filmes | `volumes/radarr` |
| Sonarr | 8989 | `http://sonarr:8989` | Séries e animes | `volumes/sonarr` |
| Prowlarr | 9696 | `http://prowlarr:9696` | Indexadores | `volumes/prowlarr` |
| Bazarr | 6767 | `http://bazarr:6767` | Legendas em PT-BR para filmes, séries e animes | `volumes/bazarr` |
| qBittorrent | 8080 (6881 tcp/udp) | `http://qbittorrent:8080` | Downloads, sem VPN por enquanto | `volumes/qbittorrent` |
| Homepage | 3000 | | Painel em abas: `#resumo` (telinha 1920×480) e `#completo` (monitor, tablet); **deploy pendente** | config neste repositório |
| Uptime Kuma | 3001 | `http://uptime-kuma:3001` | Testa os serviços e avisa no Telegram; página de status `servidor` | `volumes/uptime-kuma` |
| Scrutiny | (nenhuma; só pelo nome) | `http://scrutiny:8080` | Saúde (SMART) dos discos; aviso no Telegram | `volumes/scrutiny` |
| Glances | 61208 (rede do host) | | Números do sistema para a Homepage (CPU, memória, temperatura, rede, discos) | nenhum |
| Komodo | 9120 | | Deploy das stacks | `volumes/komodo` |
| MaraToma | 8765 | | Diário de animes (imagem feita do GitHub `jamaltec/MaraToma`) | `volumes/maratoma/data` |
| Traefik (local) | 80 e 443 | | Nomes internos com HTTPS (`https://<nome>.jamaltec.com`), certificado coringa via Cloudflare DNS-01 | `volumes/traefik/acme.json` |
| traefik-kop | (nenhuma; rede do host) | | Publica no Traefik remoto (via NetBird `wt0`) só os labels `kop.public.traefik.*` | variáveis no Komodo |

Pastas raiz: Radarr `/media/filmes`; Sonarr `/media/series` e `/media/animes`; qBittorrent salva em `/media/downloads`.

Categorias do qBittorrent: `radarr` (filmes) e `tv-sonarr` (séries e animes). Torrent adicionado à mão sem categoria fica parado em `downloads`; com a categoria, o Radarr/Sonarr importa sozinho, desde que o filme ou a série já esteja cadastrado.

Idioma (06/12/2026): Radarr e Sonarr têm os formatos `PT-BR (idioma)` (+100), `PT-BR (título)` (+100) e `Legenda PT-BR` (+30) em todos os perfis; o Radarr tem também `Dual áudio` (+25) e o idioma dos perfis em "Any" (antes "Original", que recusava versões só dubladas). Upgrades continuam desligados: arquivo existente não é trocado.

Ordem de escolha no Radarr e no Sonarr (22/12/2026): **dublado, depois legendado, depois qualidade**. Dublado vence até um Remux em inglês.

- **Perfis `HD-1080p` (Radarr e Sonarr) e `HD - 720p/1080p` (Radarr):** as qualidades aceitas formam um grupo só, para os pontos dos formatos decidirem antes da qualidade. O perfil `Any` do Radarr não mudou.
- **Pontos:** dublado ou dual com português, 202 a 237; "Portuguese" sem dizer se é do Brasil, 67; legendado, 31 a 37; dual sem idioma, 18; inglês, 7 (WEB), 8 (Bluray) ou 9 (Remux). Estes valores substituem os de 06/12.
- **Tamanho máximo no Radarr (MB por minuto):** WEB-DL e WEBRip 1080p em 100, Bluray 1080p em 150 (antes 46, 63,6 e 82,8). Com o limite antigo, os arquivos grandes em português eram recusados antes de o idioma contar. O Sonarr não precisou mudar.
- **"Download Propers and Repacks" em "Do Not Prefer"** nos dois, para um REPACK em inglês não passar na frente. Arquivo com defeito: procurar o REPACK pela busca interativa.
- **Prowlarr:** Amigos Share Club (ASC) com prioridade 10; os outros em 25 (número menor vence, só no desempate). A conta do ASC é apagada após 90 dias sem acesso ao site.
- **Para desfazer:** valores antigos em `~/backup-arr-2026-12-21` e `~/backup-arr-2026-12-22`, no servidor.

Quem trabalha nos arquivos de mídia roda como UID/GID 1000.

### Fluxo de deploy

1. Mudar o compose neste repositório.
2. `git pull` em `/srv/docker/docker-infra`.
3. Deploy da stack no Komodo e conferir os logs.

## Configurações do sistema

| O quê | Como ficou | Por quê |
| --- | --- | --- |
| Suspensão | `systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target` | A tela na USB da placa-mãe enviava "Suspend key pressed" e o PC dormia |
| Tela não apaga | `gsettings` `idle-delay 0` e bloqueio de tela desligado | Telinha como monitor fixo |
| Telinha | Orientação girada nas Configurações; `btop` com `shown_boxes = "cpu net"` | A tela tem só 21 linhas de terminal |
| Editor | Helix como `editor` do sistema e `EDITOR`/`VISUAL`/`SYSTEMD_EDITOR` no `.bashrc` | Preferência |

## Acesso externo

- Domínio `midia.astrum.app.br` apontava para o Jellyfin; parou de responder depois do reboot de 14/11/2026. Origem a descobrir.
- Há uma VPN `wt0` ligada, provavelmente o NetBird (`netbird status` para confirmar).
- A internet de casa está atrás de **CGNAT**: não há IP público nem IPv6 (conferido em 06/12/2026).
- Oracle Cloud grátis descartada: no Brasil o cadastro só aceita conta "Corporate", com CNPJ.
- Caminho atual: **traefik-kop** (stack neste repositório) publica as rotas dos containers num Traefik remoto (namespace `astrum`), pela VPN NetBird. Containers entram com os labels `kop.namespace=astrum` e `kop.public.traefik.*` (o traefik-kop roda com `DOCKER_PREFIX=kop.public`; labels `traefik.*` comuns são do Traefik local).
- **Públicos** (passam pelo Traefik remoto; labels `kop.public.traefik.*`; registro na Cloudflare apontando para a máquina do Traefik remoto, certresolver `cf`):
  - Jellyfin: `https://jamidia.jamaltec.com`
  - Seerr: `https://seerr.jamaltec.com`
- **Internos** (só em casa ou pelo Tailscale; Traefik local no servidor; labels `traefik.*`), passo a passo em `docs/NOMES-INTERNOS.md`:

  | Nome | Serviço |
  | --- | --- |
  | `jellyfin.jamaltec.com` | Jellyfin direto, sem dar a volta pela internet |
  | `radarr`, `sonarr`, `prowlarr`, `bazarr` `.jamaltec.com` | os próprios |
  | `qbit.jamaltec.com` | qBittorrent |
  | `painel.jamaltec.com` | Homepage |
  | `komodo.jamaltec.com` | Komodo (rota em `stacks/compose/traefik/dynamic/komodo.yaml`) |
  | `maratoma.jamaltec.com` | MaraToma |
  | `traefik.jamaltec.com` | painel do Traefik local |
  | `uptime.jamaltec.com` | Uptime Kuma |
  | `scrutiny.jamaltec.com` | Scrutiny |

  Como funciona: registro coringa `*.jamaltec.com` na Cloudflare apontando para `192.168.0.45` (nuvem cinza, só DNS).
  Os registros `jamidia` e `seerr` são específicos e continuam valendo. Fora de casa, o **Tailscale** leva `192.168.0.45` até o servidor (rota `192.168.0.45/32` anunciada pelo JamalServer). O NetBird fica só para o Traefik remoto. Decisão do dono em 14/12/2026.
  Certificado: um só, `*.jamaltec.com`, tirado pelo Traefik local com o token da Cloudflare em `/srv/docker/env_files/traefik.env`.
- Radarr, Sonarr, Prowlarr e qBittorrent **saíram da internet** em 13/12/2026 (a chave de API do Radarr vazou num print; trocar a chave).
- **Ficam fora da internet de propósito**: Komodo (controla o Docker inteiro), Homepage, MaraToma, Bazarr (não têm login) e, desde 13/12/2026, Radarr, Sonarr, Prowlarr e qBittorrent. Decisão do dono em 06/12/2026.

## Outros aparelhos

| Aparelho | Detalhe | Papel |
| --- | --- | --- |
| PC principal | Windows, nome `desktop-h7roema`, RTX 4060 Ti, HD de 2 TB | Destino de backup; nó do Tdarr para AV1 no futuro |
| Tablet | Galaxy Tab S6 Lite | Painel de sensores do PC; Homepage (`#completo`) quando sobrar |

## Histórico

| Data | O que aconteceu |
| --- | --- |
| 14/11/2026 | Filmes copiados do HD externo (NTFS) para o pool; limpeza de duplicados e 720p; HD externo formatado em ext4 |
| 14/11/2026 | Reboot inesperado no meio da cópia; disco1 não montou no boot; proteções do fstab adicionadas |
| 15/11/2026 | Stacks de Sonarr, Radarr, Seerr, qBittorrent e Prowlarr; rede `media` |
| 16/11/2026 | Stack do Homepage |
| 17/11/2026 | Telinha de 8,8" instalada; suspensão causada pela tela na USB; suspensão bloqueada |
| 05/12/2026 | Stack do MaraToma (diário de animes), que sai do PC Windows e passa a rodar no servidor |
| 05/12/2026 | disco1 não montou porque o cabo do HD estava desligado; religado e reiniciado, pool de volta a 915 GB. HD externo (`disco3`) segue sem montar |
| 06/12/2026 | Internet de casa atrás de CGNAT (sem IP público nem IPv6); Oracle grátis no Brasil exige CNPJ. Stack traefik-kop para publicar rotas num Traefik remoto via NetBird |
| 06/12/2026 | Radarr/Sonarr preferem PT-BR (formatos personalizados); stack do Bazarr para legendas |
| 14/12/2026 | Planejado: Homepage em abas; stacks Uptime Kuma, Scrutiny e Glances; avisos no Telegram; nomes internos fora de casa pelo Tailscale |
| 13/12/2026 | Traefik local com nomes internos `<nome>.jamaltec.com` e HTTPS; Radarr, Sonarr, Prowlarr e qBittorrent saem da internet; traefik-kop passa a ler só `kop.public.*` |
| 21/12/2026 | Amigos Share Club no Prowlarr; Radarr e Sonarr passam a preferir português entre WEB, Bluray e HDTV da mesma resolução; pasta da coleção "Lord of War" corrigida no Radarr |
| 22/12/2026 | Radarr e Sonarr: dublado, depois legendado, depois qualidade; tamanho máximo dos filmes 1080p aumentado no Radarr |

## Onde está o resto

- Passo a passo dos nomes internos: `docs/NOMES-INTERNOS.md`; da Homepage: `docs/HOMEPAGE.md`

- Guia de estudos e pendências do servidor: <https://claude.ai/artifact/PKNfMPh5K12RGXGvAL5KfQ>
- Setup físico (case da tela, fonte, tablet): <https://claude.ai/artifact/1R7LVNEXDNVssaZKg1uAsT>
- Lista de filmes e excluídos: <https://claude.ai/artifact/Nw5nkg38gWfcxh3MqKMPbh>
