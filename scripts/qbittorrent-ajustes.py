#!/usr/bin/env python3
"""Aplica no qBittorrent do servidor os mesmos ajustes de conexão do PC principal.

Uso (com o container PARADO, senão o qBittorrent sobrescreve ao fechar):
    docker stop qbittorrent
    python3 scripts/qbittorrent-ajustes.py /srv/docker/volumes/qbittorrent/config/qBittorrent/qBittorrent.conf
    docker start qbittorrent

Faz uma cópia de segurança (.bak-ajustes) antes de mudar. Não mexe em senha,
pasta de download, porta nem no limite de semeadura.
"""
import shutil
import sys

AJUSTES = {
    "Session\\MaxConnections": "600",
    "Session\\MaxConnectionsPerTorrent": "150",
    "Session\\MaxUploads": "40",
    "Session\\MaxUploadsPerTorrent": "8",
    "Session\\DHTEnabled": "true",
    "Session\\PeXEnabled": "true",
    "Session\\LSDEnabled": "true",
    "Session\\Encryption": "0",
    "Session\\AnnounceToAllTrackers": "true",
    "Session\\AnnounceToAllTiers": "true",
    "Session\\QueueingSystemEnabled": "false",
    "Session\\AddTrackersEnabled": "true",
    "Session\\AdditionalTrackers": r"udp://open.stealth.si:80/announce\nudp://tracker.opentrackr.org:1337/announce\nudp://tracker.torrent.eu.org:451/announce\nudp://open.demonii.com:1337/announce\nudp://open.tracker.cl:1337/announce\nudp://exodus.desync.com:6969/announce\nudp://tracker.qu.ax:6969/announce\nudp://tracker-udp.gbitt.info:80/announce\nudp://tracker.corpscorp.online:80/announce\nudp://tracker.startwork.cv:1337/announce\nudp://tracker.bittor.pw:1337/announce\nudp://tracker2.dler.org:80/announce\nhttp://tracker.dler.org:6969/announce\nhttp://tracker.dler.com:6969/announce\nudp://explodie.org:6969/announce\nudp://tracker.tryhackx.org:6969/announce\nudp://tracker.t-rb.org:6969/announce\nudp://tracker.ixuexi.click:6969/announce\nudp://tracker.edkj.club:6969/announce\nhttps://tracker.aburaya.live:443/announce",
}

caminho = sys.argv[1]
shutil.copy2(caminho, caminho + ".bak-ajustes")
with open(caminho, encoding="utf-8") as f:
    linhas = f.read().splitlines()

if "[BitTorrent]" not in linhas:
    linhas += ["", "[BitTorrent]"]
inicio = linhas.index("[BitTorrent]") + 1
fim = next((i for i in range(inicio, len(linhas)) if linhas[i].startswith("[")), len(linhas))

faltam = dict(AJUSTES)
for i in range(inicio, fim):
    chave = linhas[i].split("=", 1)[0]
    if chave in faltam:
        linhas[i] = f"{chave}={faltam.pop(chave)}"
linhas[inicio:inicio] = [f"{k}={v}" for k, v in faltam.items()]

with open(caminho, "w", encoding="utf-8") as f:
    f.write("\n".join(linhas) + "\n")
print("Ajustes aplicados:", len(AJUSTES), "| cópia em", caminho + ".bak-ajustes")
