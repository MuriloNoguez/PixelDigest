"""Histórico e adiamentos locais, com transações entre motor e interface."""
import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config


class Central:
    def __init__(self, cfg, arquivo=None):
        self.cfg = cfg
        self.pausado_ate=0
        self.lock = threading.RLock()
        self.db = sqlite3.connect(':memory:' if cfg.get('demo') else str(arquivo or config.DATA / 'notificacoes.sqlite3'), check_same_thread=False)
        if not cfg.get('demo'):
            Path(arquivo or config.DATA / 'notificacoes.sqlite3').chmod(0o600)
        self.db.execute('''CREATE TABLE IF NOT EXISTS avisos
            (id TEXT PRIMARY KEY, chave TEXT UNIQUE, criado REAL, titulo TEXT, texto TEXT,
             payload TEXT, visto INTEGER DEFAULT 0, estado TEXT, proximo REAL)''')
        self.db.commit()

    def registrar(self, titulo, texto, cor='#5ab0ff', chave=None, somente_historico=False, **opcoes):
        id_ = uuid.uuid4().hex
        with self.lock, self.db:
            cursor = self.db.execute('INSERT OR IGNORE INTO avisos VALUES (?,?,?,?,?,?,0,?,?)',
                (id_, chave, time.time(), titulo, texto,
                 json.dumps({'cor': cor, **opcoes}), 'historico' if somente_historico else 'pendente', time.time()))
            if not cursor.rowcount:
                return None
            # Limite local; nunca descartar adiamentos ainda pendentes.
            self.db.execute("DELETE FROM avisos WHERE estado IN ('enviado','historico','expirado') AND id NOT IN (SELECT id FROM avisos ORDER BY criado DESC LIMIT 2000)")
        return id_

    def listar(self, busca='', so_nao_vistos=False, limite=80):
        with self.lock:
            cursor = self.db.execute('SELECT id,criado,titulo,texto,payload,visto,estado,proximo FROM avisos WHERE (titulo LIKE ? OR texto LIKE ?) AND (?=0 OR visto=0) ORDER BY criado DESC LIMIT ?',
                                    (f'%{busca}%', f'%{busca}%', int(so_nao_vistos), limite))
            return [dict(zip(('id','criado','titulo','texto','payload','visto','estado','proximo'), r)) for r in cursor.fetchall()]

    def ver(self, id_=None):
        with self.lock, self.db:
            if id_:
                self.db.execute('UPDATE avisos SET visto=1 WHERE id=?', (id_,))
            else:
                self.db.execute('UPDATE avisos SET visto=1')

    def adiar(self, id_, segundos, agora=None):
        if not 60 <= segundos <= 7 * 86400:
            raise ValueError('Escolha um adiamento entre um minuto e sete dias')
        with self.lock, self.db:
            self.db.execute("UPDATE avisos SET estado='adiado', proximo=?, visto=0 WHERE id=?", ((agora or time.time()) + segundos, id_))

    def silencio(self, instante, prioridade=3):
        if instante < self.pausado_ate:
            return True
        n = self.cfg.get('notificacoes', {}).get('silencio', {})
        if not n.get('ativo') or prioridade >= 4 and n.get('permitir_urgentes', True):
            return False
        local = datetime.fromtimestamp(instante, ZoneInfo(self.cfg['usuario']['fuso']))
        minuto = local.hour * 60 + local.minute
        def converter(s):
            h, m = map(int, s.split(':'))
            return h * 60 + m
        inicio, fim = converter(n.get('inicio', '22:00')), converter(n.get('fim', '07:00'))
        return inicio <= minuto < fim if inicio < fim else minuto >= inicio or minuto < fim

    def entregar(self, enviar, agora=None):
        """O motor executa em uma thread única; UI pode adiar durante a entrega."""
        agora = time.time() if agora is None else agora
        self.recuperar_entregas(agora)
        with self.lock:
            linhas = self.db.execute("SELECT id,titulo,texto,payload FROM avisos WHERE estado IN ('pendente','adiado') AND proximo<=? ORDER BY criado LIMIT 30", (agora,)).fetchall()
        for id_, titulo, texto, bruto in linhas:
            payload = json.loads(bruto)
            if payload.get('expira_em') and agora >= payload['expira_em']:
                with self.lock, self.db:
                    self.db.execute("UPDATE avisos SET estado='expirado' WHERE id=?", (id_,))
                continue
            payload.pop('expira_em', None)
            if self.silencio(agora, payload.get('prioridade', 3)):
                continue
            with self.lock, self.db:
                cursor = self.db.execute("UPDATE avisos SET estado='enviando',proximo=? WHERE id=? AND estado IN ('pendente','adiado') AND proximo<=?", (agora+300, id_, agora))
            if not cursor.rowcount:
                continue
            try:
                enviar(titulo, texto, aviso_id=id_, **payload)
            except Exception:
                with self.lock, self.db:
                    self.db.execute("UPDATE avisos SET estado='pendente',proximo=? WHERE id=? AND estado='enviando'", (agora + 300, id_))
            else:
                with self.lock, self.db:
                    self.db.execute("UPDATE avisos SET estado='enviado' WHERE id=? AND estado='enviando'", (id_,))

    def recuperar_entregas(self, agora=None):
        with self.lock, self.db:
            self.db.execute("UPDATE avisos SET estado='pendente' WHERE estado='enviando' AND proximo<=?", (time.time() if agora is None else agora,))
