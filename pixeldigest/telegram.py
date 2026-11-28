"""Bot Telegram dedicado: avisos e ações autorizadas pelo chat privado escolhido."""
import hashlib
import json
import logging
import threading

from . import config, net

log=logging.getLogger(__name__)


def chamar(token, metodo, dados=None, client=None):
    if not token or ':' not in token:
        raise config.ConfigError('Configure o token do bot criado pelo BotFather')
    r=net.request('Telegram','POST',f'https://api.telegram.org/bot{token}/{metodo}',json=dados or {},
                  client=client,retries=1,timeout=12)
    try:
        resposta=r.json()
    except ValueError as exc:
        raise net.ApiError('Telegram','resposta inválida') from exc
    if not resposta.get('ok'):
        raise net.ApiError('Telegram','requisição recusada; confira o bot e o chat autorizado')
    return resposta.get('result')


def descobrir_chats(token):
    chamar(token,'getMe')
    atualizacoes=chamar(token,'getUpdates',{'timeout':0,'allowed_updates':['message'],'limit':50})
    chats={}
    for evento in atualizacoes or []:
        chat=evento.get('message',{}).get('chat',{})
        if chat.get('type')=='private':
            chats[str(chat['id'])]=(chat.get('first_name') or chat.get('username') or 'Chat privado')
    return list(chats.items())


def payload(chat,titulo,texto,aviso_id=None):
    p={'chat_id':str(chat),'text':f'{titulo}\n\n{texto}'[:4000],'link_preview_options':{'is_disabled':True}}
    if aviso_id:
        p['reply_markup']={'inline_keyboard':[[{'text':'Marcar visto','callback_data':'pd:v:'+aviso_id},
                                             {'text':'Adiar 10 min','callback_data':'pd:a:'+aviso_id}]]}
    return p


class ControleTelegram(threading.Thread):
    def __init__(self, token, chat, central, pasta=None):
        super().__init__(name='telegram-acoes',daemon=True)
        self.token,self.chat,self.central=token,str(chat),central
        self.parar=threading.Event()
        self.client=None
        self.arquivo=(pasta or config.DATA)/'telegram-offset.json'
        self.bot=hashlib.sha256(token.encode()).hexdigest()[:24]
        self.offset=0
        try:
            dados=json.loads(self.arquivo.read_text())
            if dados.get('bot')==self.bot and dados.get('chat')==self.chat:
                self.offset=max(0,int(dados['offset']))
        except (OSError,ValueError,TypeError,KeyError):
            pass

    def processar(self,eventos):
        for evento in eventos:
            if self.parar.is_set():
                return
            update=int(evento['update_id'])
            if update<self.offset:
                continue
            callback=evento.get('callback_query',{})
            chat=callback.get('message',{}).get('chat',{})
            partes=callback.get('data','').split(':')
            autorizado=str(chat.get('id'))==self.chat and chat.get('type')=='private'
            if autorizado and len(partes)==3 and partes[0]=='pd' and len(partes[2])==32:
                if partes[1]=='v':
                    self.central.ver(partes[2])
                elif partes[1]=='a':
                    self.central.adiar(partes[2],600)
            self.offset=update+1
            config.gravar_atomico(self.arquivo,json.dumps({'bot':self.bot,'chat':self.chat,'offset':self.offset}))
            if callback.get('id') and autorizado:
                chamar(self.token,'answerCallbackQuery',{'callback_query_id':callback['id'],'text':'Ação recebida'},client=self.client)

    def conferir(self):
        eventos=chamar(self.token,'getUpdates',{'offset':self.offset,'timeout':0,'allowed_updates':['callback_query'],'limit':50},client=self.client)
        self.processar(eventos or [])

    def run(self):
        while not self.parar.is_set():
            try:
                self.conferir()
            except (net.ApiError,config.ConfigError,OSError,ValueError):
                log.warning('Telegram: não foi possível consultar ações; nova tentativa em 30 s')
            self.parar.wait(30)
