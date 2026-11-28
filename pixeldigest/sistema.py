"""Métricas locais em uma thread própria; nenhuma informação sai do computador."""
from dataclasses import dataclass
from pathlib import Path
import threading

import psutil


@dataclass(frozen=True)
class Medidas:
    cpu: float | None = None
    ram: float | None = None
    ram_usada: float = 0
    ram_total: float = 0
    disco: float | None = None
    bateria: float | None = None
    carregando: bool = False
    erro: str = ""


def coletar(cpu_pronta=True):
    erros = []
    cpu, ram, disco, bateria = None, None, None, None
    usada, total, carregando = 0, 0, False
    try:
        valor = psutil.cpu_percent(interval=None)
        cpu = valor if cpu_pronta else None
    except (OSError, psutil.Error):
        erros.append("CPU")
    try:
        memoria = psutil.virtual_memory()
        ram, usada, total = memoria.percent, memoria.total - memoria.available, memoria.total
    except (OSError, psutil.Error):
        erros.append("RAM")
    try:
        disco = psutil.disk_usage(str(Path.home())).percent
    except (OSError, psutil.Error):
        erros.append("disco")
    try:
        carga = psutil.sensors_battery()
        if carga:
            bateria, carregando = carga.percent, carga.power_plugged
    except (OSError, psutil.Error, AttributeError, NotImplementedError):
        pass  # desktop sem bateria ou plataforma sem suporte
    erro = "Sem leitura: " + ", ".join(erros) if erros else ""
    return Medidas(cpu, ram, usada, total, disco, bateria, carregando, erro)


class MonitorSistema(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True, name="monitor-sistema")
        self.parar = threading.Event()
        self.medidas = Medidas()

    def run(self):
        self.medidas = coletar(cpu_pronta=False)
        while not self.parar.wait(2):
            self.medidas = coletar()


class AlertasSistema:
    """CPU sustentada e limites com intervalo mínimo entre avisos."""
    def __init__(self):
        self.cpu_desde = None
        self.ultimo = {}

    def conferir(self, medidas, opcoes, agora):
        if not opcoes.get('ativo', True):
            self.cpu_desde = None
            return []
        eventos = []
        if medidas.cpu is not None and medidas.cpu >= opcoes.get('cpu', 90):
            if self.cpu_desde is None:
                self.cpu_desde = agora
            cpu_alta = agora - self.cpu_desde >= opcoes.get('cpu_segundos', 300)
        else:
            self.cpu_desde, cpu_alta = None, False
        candidatos = [
            ('cpu', cpu_alta, 'CPU elevada por vários minutos', f'CPU em {medidas.cpu or 0:.0f}%. Confira os aplicativos abertos.'),
            ('disco', medidas.disco is not None and medidas.disco >= opcoes.get('disco', 90), 'Pouco espaço em disco', f'Disco da pasta pessoal com {medidas.disco or 0:.0f}% utilizado.'),
            ('bateria', medidas.bateria is not None and medidas.bateria <= opcoes.get('bateria', 20) and not medidas.carregando,
             'Bateria baixa', f'Bateria em {medidas.bateria or 0:.0f}%. Conecte o carregador.'),
        ]
        for chave, ativo, titulo, texto in candidatos:
            if ativo and agora - self.ultimo.get(chave, float('-inf')) >= 21600:
                eventos.append((chave, titulo, texto))
                self.ultimo[chave] = agora
        return eventos
