"""Coletor do painel: mede o servidor e entrega os números para a Homepage (v3).

Só lê. Não altera nada no servidor e não precisa de senha.
  /agora.json      processador, memória, temperatura, último reset, recorde, discos e pastas
  /historico.json  uma linha por minuto das últimas 24 horas (gráficos da aba Inicial)

O que não tiver leitura sai como null, e o painel mostra "sem dados".
"""
import glob
import json
import os
import threading
import time
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ===== AJUSTE AQUI (ou no compose.yaml, em "environment") =====
DISCOS = os.environ.get("DISCOS", "disco1 disco2 disco4 disco5").split()  # pastas em /mnt
POOL = os.environ.get("POOL", "/srv/midia")
SCRUTINY = os.environ.get("SCRUTINY", "http://scrutiny:8080")
MEDIR_PASTAS_A_CADA = 6 * 3600  # segundos
MEDIR_DISCOS_A_CADA = 60
RECORDE_DIAS = os.environ.get("RECORDE_DIAS", "0")  # recorde de antes do coletor existir; só vale se for maior
AMOSTRA = 5  # segundos entre uma leitura e outra do processador
# ===============================================================

HISTORICO = "/dados/historico.json"
RECORDE = "/dados/recorde.json"
MINUTOS = 24 * 60

agora = {"cpu": None, "temp": None, "mem": None, "ligado_em": None, "recorde": None, "discos": None, "pool": None, "pastas": None}
historico = deque(maxlen=MINUTOS)  # [horário, processador %, temperatura, memória %]
saude = {}  # número (WWN) e letra do disco -> leitura do Scrutiny


def ler(caminho):
    with open(caminho) as f:
        return f.read().strip()


def aviso(*texto):
    print(time.strftime("%d/%m %H:%M:%S"), *texto, flush=True)


# ---------- processador, memória e temperatura ----------
def tempos_cpu():
    v = [int(x) for x in ler("/proc/stat").splitlines()[0].split()[1:9]]
    return sum(v), v[3] + v[4]  # total, parado


def memoria():
    m = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in ler("/proc/meminfo").splitlines()}
    return {"total": m["MemTotal"], "uso": m["MemTotal"] - m["MemAvailable"]}


def temperatura():
    """Sensor "Package" do processador Intel (ou o mais quente dos núcleos)."""
    for pasta in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            if ler(pasta + "/name") not in ("coretemp", "k10temp"):
                continue
            leituras = {}
            for arq in glob.glob(pasta + "/temp*_input"):
                try:
                    nome = ler(arq.replace("_input", "_label"))
                except OSError:
                    nome = arq
                leituras[nome] = int(ler(arq)) / 1000
            pacote = [v for n, v in leituras.items() if n.startswith(("Package", "Tctl"))]
            if leituras:
                return round(max(pacote or leituras.values()), 1)
        except (OSError, ValueError):
            continue
    return None


# ---------- recorde de tempo ligado ----------
def ler_recorde():
    """Devolve (recorde em segundos, pode gravar). Arquivo com defeito não é apagado."""
    try:
        minimo = int(float(RECORDE_DIAS) * 86400)
    except (ValueError, OverflowError):
        aviso("RECORDE_DIAS deve ser só um número:", RECORDE_DIAS)
        minimo = 0
    try:
        return max(minimo, int(json.loads(ler(RECORDE))["segundos"])), True
    except FileNotFoundError:
        return minimo, True
    except (OSError, ValueError, KeyError, TypeError) as e:
        aviso("recorde não pôde ser lido:", repr(e))
        return minimo, False


def medir_recorde():
    """Maior tempo ligado sem reiniciar. Enquanto o atual for o maior, o recorde sobe junto."""
    recorde, gravar = ler_recorde()
    avisado = False
    while True:
        try:
            ligado = int(float(ler("/proc/uptime").split()[0]))
            recorde = max(recorde, ligado)
            agora["recorde"] = recorde
            if gravar and recorde == ligado:
                with open(RECORDE + ".novo", "w") as f:
                    json.dump({"segundos": recorde}, f)
                os.replace(RECORDE + ".novo", RECORDE)
        except (OSError, ValueError) as e:
            if not avisado:
                aviso("recorde:", repr(e))
                avisado = True
        time.sleep(60)


def medir_sistema():
    antes, minuto, soma = tempos_cpu(), int(time.time() // 60), []
    while True:
        time.sleep(AMOSTRA)
        try:
            depois = tempos_cpu()
            total, parado = depois[0] - antes[0], depois[1] - antes[1]
            antes = depois
            uso = round(max(0, min(100, 100 * (1 - parado / total))), 1) if total else None
            mem, temp = memoria(), temperatura()
            agora.update(cpu=uso, temp=temp, mem=mem, ligado_em=int(time.time() - float(ler("/proc/uptime").split()[0])))
            soma.append((uso, temp, 100 * mem["uso"] / mem["total"]))
            if int(time.time() // 60) != minuto:
                medias = []
                for coluna in zip(*soma):
                    v = [x for x in coluna if x is not None]
                    medias.append(round(sum(v) / len(v), 1) if v else None)
                historico.append([minuto * 60, *medias])
                minuto, soma = int(time.time() // 60), []
                guardar()
        except Exception as e:  # uma leitura ruim não pode parar as próximas
            aviso("sistema:", repr(e))


def guardar():
    try:
        with open(HISTORICO + ".novo", "w") as f:
            json.dump(list(historico), f)
        os.replace(HISTORICO + ".novo", HISTORICO)
    except OSError:
        pass  # sem a pasta /dados, o histórico só recomeça quando o contêiner reinicia


def recuperar():
    try:
        limite = time.time() - MINUTOS * 60
        historico.extend(l for l in json.loads(ler(HISTORICO)) if l[0] > limite)
    except (OSError, ValueError):
        aviso("histórico começando do zero")


# ---------- discos ----------
def montado(caminho):
    """Verdadeiro se há um disco montado ali. Pasta vazia no SSD (disco caiu) dá falso."""
    return os.stat(caminho).st_dev != os.stat("/mnt").st_dev


def aparelho(caminho):
    """Pasta em /sys do disco físico onde o caminho está montado."""
    d = os.stat(caminho).st_dev
    real = os.path.realpath(f"/sys/dev/block/{os.major(d)}:{os.minor(d)}")
    return os.path.dirname(real) if os.path.exists(real + "/partition") else real


def disco(nome, caminho):
    r = {"nome": nome, "modelo": None, "usado": None, "total": None, "montado": False, "horas": None, "falha": None, "realocados": None}
    try:
        if caminho != "/mnt" and not montado(caminho):
            return r
        s = os.statvfs(caminho)
        r.update(montado=True, usado=(s.f_blocks - s.f_bfree) * s.f_frsize, total=s.f_blocks * s.f_frsize)
        sys = aparelho(caminho)
        r["total"] = int(ler(sys + "/size")) * 512
        r["modelo"] = ler(sys + "/device/model")
        wwid = ler(sys + "/device/wwid").lower()
        # pelo número do disco; pela letra (sda, sdb...), que pode mudar, só se ele não informar número
        r.update(saude.get(wwid[4:] if wwid.startswith("naa.") else os.path.basename(sys)) or {})
    except OSError as e:
        aviso(nome + ":", e)
    return r


def buscar(caminho):
    with urllib.request.urlopen(SCRUTINY + "/api/" + caminho, timeout=20) as r:
        return json.load(r)["data"]


def ler_saude():
    novo = {}
    for chave, d in buscar("summary")["summary"].items():
        dev, smart = d["device"], d.get("smart") or {}
        item = {"horas": smart.get("power_on_hours"), "falha": dev["device_status"] in (1, 2, 3), "realocados": None}
        try:
            ultimo = buscar(f"device/{chave}/details?duration_key=week")["smart_results"][0]
            item["realocados"] = ultimo["attrs"]["5"]["raw_value"]  # atributo 5: setores realocados
        except Exception:
            pass  # SSD e discos USB nem sempre informam
        novo[(dev.get("wwn") or "").lower().replace("0x", "")] = item
        novo[dev["device_name"].split("/")[-1]] = item
    saude.clear()
    saude.update(novo)


def medir_discos():
    proxima_saude = 0
    while True:
        if time.time() > proxima_saude:
            try:
                ler_saude()
                proxima_saude = time.time() + 3600
            except Exception as e:
                aviso("Scrutiny:", repr(e))
                proxima_saude = time.time() + 300
        agora["discos"] = [disco("Sistema", "/mnt")] + [disco(n, "/mnt/" + n) for n in DISCOS]
        try:
            if montado(POOL):
                s = os.statvfs(POOL)
                agora["pool"] = {"total": s.f_blocks * s.f_frsize, "livre": s.f_bavail * s.f_frsize}
            else:
                agora["pool"] = None
        except OSError as e:
            agora["pool"] = None
            aviso("pool:", e)
        time.sleep(MEDIR_DISCOS_A_CADA)


# ---------- tamanho das pastas ----------
def raizes():
    """Onde medir: os discos do pool, um a um. No pool (mergerfs), o mesmo arquivo em duas
    pastas pode aparecer com números diferentes e seria somado duas vezes; no disco, não."""
    r = []
    for d in DISCOS:
        try:
            if montado("/mnt/" + d):
                r.append("/mnt/" + d)
        except OSError as e:
            aviso(d + ":", e)
    return r or [POOL]


def medir_pastas():
    while True:
        try:
            if montado(POOL):
                # "downloads" por último: o que já está na biblioteca é o mesmo arquivo (hardlink) e não soma de novo
                nomes = sorted((e.name for e in os.scandir(POOL) if e.is_dir(follow_symlinks=False) and not e.name.startswith((".", "lost+found"))), key=lambda n: (n == "downloads", n))
                onde, vistos, saida = raizes(), set(), []
                for nome in nomes:
                    soma = repetido = 0
                    for raiz, _, arquivos in (x for o in onde for x in os.walk(os.path.join(o, nome))):
                        for a in arquivos:
                            try:
                                s = os.lstat(os.path.join(raiz, a))
                            except OSError:
                                continue
                            tamanho = s.st_blocks * 512
                            if s.st_nlink > 1:
                                if (s.st_dev, s.st_ino) in vistos:
                                    repetido += tamanho
                                    continue
                                vistos.add((s.st_dev, s.st_ino))
                            soma += tamanho
                    saida.append({"nome": nome, "bytes": soma, "repetido": repetido})
                agora["pastas"] = saida
                aviso("pastas medidas:", ", ".join(f"{p['nome']} {p['bytes'] / 1e9:.0f} GB" + (f" (mais {p['repetido'] / 1e9:.0f} GB repetidos)" if p["repetido"] >= 1e9 else "") for p in saida))
            else:
                agora["pastas"] = None
                aviso("pool não está montado")
        except OSError as e:
            aviso("pastas:", e)
        time.sleep(MEDIR_PASTAS_A_CADA if agora["pastas"] else 300)


class Pagina(BaseHTTPRequestHandler):
    def do_GET(self):
        dados = {"/agora.json": agora, "/historico.json": {"linhas": list(historico)}}.get(self.path.split("?")[0])
        corpo = json.dumps(dados).encode()
        self.send_response(404 if dados is None else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    recuperar()
    # cada medição em sua linha: um disco travado não para o processador nem a memória
    for tarefa in (medir_sistema, medir_recorde, medir_discos, medir_pastas):
        threading.Thread(target=tarefa, daemon=True).start()
    aviso("coletor no ar")
    ThreadingHTTPServer(("", 8000), Pagina).serve_forever()
