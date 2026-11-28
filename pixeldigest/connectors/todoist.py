"""Leitura de tarefas Todoist pela API oficial v1, sem modificar a conta."""
from datetime import datetime, time
from urllib.parse import quote

from .base import Conector
from .. import net
from ..models import Item, NORMAL, ALTA, URGENTE

API='https://api.todoist.com/api/v1/'


class TodoistConector(Conector):
    tipo='todoist'

    def coletar(self):
        token=self.opcao('token')
        cursor=None
        itens=[]
        self.avisos=[]
        for _ in range(10):
            params={'limit':100}
            if cursor:
                params['cursor']=cursor
            if self.opcoes.get('projeto_id'):
                params['project_id']=str(self.opcoes['projeto_id'])
            dados=net.get_json('Todoist',API+'tasks',client=self.client,params=params,headers={'Authorization':'Bearer '+token})
            if not isinstance(dados,dict) or not isinstance(dados.get('results'),list):
                raise net.ApiError('Todoist','formato de tarefas inesperado')
            for tarefa in dados['results']:
                if tarefa.get('is_completed'):
                    continue
                due=tarefa.get('due') or {}
                quando=None
                try:
                    if due.get('datetime'):
                        quando=datetime.fromisoformat(due['datetime'].replace('Z','+00:00'))
                        quando=quando.replace(tzinfo=self.fuso) if quando.tzinfo is None else quando.astimezone(self.fuso)
                    elif due.get('date'):
                        quando=datetime.combine(datetime.fromisoformat(due['date']).date(),time(23,59),self.fuso)
                except (ValueError,TypeError):
                    pass
                prioridade={4:URGENTE,3:ALTA}.get(tarefa.get('priority'),NORMAL)
                if quando and quando<self.agora():
                    prioridade=URGENTE
                id_=str(tarefa['id'])
                itens.append(Item(self.empresa,'todoist','tarefa',tarefa.get('content') or '(sem título)',
                                  detalhe=(tarefa.get('description') or '')[:200],quando=quando,
                                  url='https://app.todoist.com/app/task/'+quote(id_,safe=''),prioridade=prioridade,id=id_))
            cursor=dados.get('next_cursor')
            if not cursor:
                break
        else:
            self.avisos.append('Mostrando até 1.000 tarefas; filtre por projeto para acompanhar mais')
        return itens
