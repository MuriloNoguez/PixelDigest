"""Widgets, histórico, regras e backups nas Configurações existentes."""
import copy
from datetime import datetime, timedelta
import json
from pathlib import Path
import time
import webbrowser
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from .. import backup, config, widgets_desktop
from . import temas
from .widgets import AMARELO, BRANCO, CINZA, VERDE, VERMELHO

LARGURA=900


class AjustesExtras:
    def numero(self, id_, x, y, largura, valor, minimo=0, maximo=100000):
        edicoes=self.__dict__.setdefault('_edicoes_numericas',{})
        if self.form.foco!=id_:
            edicoes[id_]=str(valor)
        texto=self.form.campo(id_,x,y,largura,edicoes.get(id_,str(valor)))
        edicoes[id_]=texto
        try:
            return max(minimo,min(maximo,int(texto)))
        except ValueError:
            return valor

    def adicionar_widget(self, tipo):
        bloco=self.cfg.setdefault('widgets',{'configurado':True,'instancias':[]})
        if len(bloco['instancias'])>=20:
            self.mensagens['widgets']=('Limite de 20 widgets. Remova algum antes de adicionar.',AMARELO)
            return
        bloco['configurado']=True
        novo=widgets_desktop.novo(tipo,len(bloco['instancias']))
        bloco['instancias'].append(novo)
        self.widget_selecionado=novo['id']
        self.form.rolagem=0
        self.cfg['tela']['manter_ativo']=True
        self.guardar_rascunho(forcar=True)

    def aba_widgets(self,x,y):
        f=self.form
        y=f.paragrafo(x,y,'Monte sua área de trabalho. Adicione vários widgets, inclusive cópias do mesmo modelo. Arraste pela faixa superior; o botão direito oferece nove posições prontas.',LARGURA,BRANCO)+18
        if __import__('sys').platform not in ('linux','win32'):
            return f.paragrafo(x,y,'Widgets disponíveis no Linux e Windows; o painel continua funcionando neste sistema.',LARGURA,AMARELO)
        bloco=self.cfg.setdefault('widgets',{'configurado':False,'instancias':[]})
        selecionado=next((w for w in bloco['instancias'] if w['id']==getattr(self,'widget_selecionado',None)),None)
        if selecionado is None:
            y=self.presets_widgets(x,y)
            y=f.secao(x,y,'Adicionar widget',LARGURA)
            for i,(tipo,nome) in enumerate(widgets_desktop.MODELOS):
                if f.botao('novo_widget_'+tipo,x+(i%3)*300,y+(i//3)*42,284,nome,h=34):
                    self.adicionar_widget(tipo)
            y+=42*((len(widgets_desktop.MODELOS)+2)//3)+12
            y=f.status(x,y,self.mensagens.get('widgets'))+8
            if not bloco['instancias']:
                return f.paragrafo(x,y,'Nenhum widget personalizado. Escolha um modelo acima e salve para colocá-lo na área de trabalho.',LARGURA)
            self.cfg['tela']['manter_ativo']=f.alternar('widgets_ativo',x,y,self.cfg['tela'].get('manter_ativo',True),'Manter os widgets ativos ao fechar o painel (Ctrl+Q encerra tudo)')
            y+=50
            y=f.secao(x,y,'Seus widgets',LARGURA)
            for w in bloco['instancias']:
                estado='Visível' if w.get('ativo',True) else 'Oculto'
                nome=dict(widgets_desktop.MODELOS)[w['tipo']]
                if f.botao('editar_widget_'+w['id'],x,y,880,f"{nome} · {w['id'][:4]} · {estado} · tela {w.get('monitor',0)+1}",h=44):
                    self.widget_selecionado=w['id']
                    self.form.rolagem,self.form.foco=0,None
                y+=54
            return y
        if f.botao('voltar_widgets',x,y,280,'Voltar aos widgets'):
            self.widget_selecionado=None
            self.form.rolagem,self.form.foco=0,None
            return y+44
        y+=56
        for w in [selecionado]:
            id_=w['id']
            y=f.secao(x,y,dict(widgets_desktop.MODELOS)[w['tipo']]+' · '+id_[:4],LARGURA)
            w['ativo']=f.alternar(id_+'ativo',x,y,w.get('ativo',True),'Mostrar este widget')
            w['travado']=f.alternar(id_+'travar',x+450,y,w.get('travado',False),'Travar posição na área de trabalho')
            y+=42
            f.texto(x,y,'Modelo')
            w['tipo']=f.opcoes(id_+'modelo',x,y+28,w['tipo'],widgets_desktop.MODELOS,280,3)
            y+=28+42*((len(widgets_desktop.MODELOS)+2)//3)
            f.texto(x,y,'Tema')
            w['tema']=f.opcoes(id_+'tema',x,y+28,w.get('tema','original'),temas.OPCOES,280,3)
            y+=78
            f.texto(x,y,'Tamanho')
            w['tamanho']=f.opcoes(id_+'tamanho',x,y+28,w.get('tamanho','medio'),[('pequeno','Pequeno'),('medio','Médio'),('grande','Grande')],280,3)
            y+=78
            for i,(campo,nome) in enumerate([('x','Posição horizontal'),('y','Posição vertical')]):
                f.texto(x+i*300,y,nome)
                w[campo]=self.numero(id_+campo,x+i*300,y+28,280,w.get(campo,0),maximo=31 if campo=='monitor' else 100000)
            y+=80
            f.texto(x,y,'Tela do computador')
            from .widget_area import listar_telas
            if '_telas' not in self.dados:
                self.dados['_telas']=listar_telas()
            telas=self.dados['_telas']
            if w.get('monitor',0) not in dict(telas):
                w['monitor']=0
            w['monitor']=f.opcoes(id_+'monitor',x,y+28,w.get('monitor',0),telas,280,3)
            y+=28+42*((len(telas)+2)//3)+12
            if f.botao(id_+'duplicar',x,y,230,'Duplicar widget'):
                if len(bloco['instancias'])<20:
                    novo=widgets_desktop.novo(w['tipo'])
                    novo.update({k:v for k,v in w.items() if k!='id'})
                    novo['x'],novo['y']=w.get('x',32)+32,w.get('y',80)+32
                    bloco['instancias'].append(novo)
            if f.botao(id_+'remover',x+260,y,230,'Remover widget',VERMELHO):
                bloco['instancias'].remove(w)
                bloco['configurado']=True
                self.widget_selecionado=None
                self.form.rolagem=0
            y+=64
        return y

    def aba_central(self,x,y):
        f=self.form
        central=getattr(getattr(self.app,'motor',None),'central',None)
        y=f.paragrafo(x,y,'Seus alertas ficam neste computador. Marcar como visto não apaga a mensagem original; adiar programa um novo aviso nos canais ativos.',LARGURA,BRANCO)+14
        if central is None:
            return f.paragrafo(x,y,'Conclua a configuração para iniciar a central.',LARGURA)
        self.busca_avisos=f.campo('buscar_avisos',x,y,500,getattr(self,'busca_avisos',''),dica='Pesquisar assunto ou remetente')
        self.nao_vistos=f.alternar('so_nao_vistos',x+530,y,getattr(self,'nao_vistos',False),'Somente não vistos')
        y+=50
        if f.botao('ler_todos',x,y,260,'Marcar todos como vistos'):
            central.ver()
        y+=56
        avisos=central.listar(self.busca_avisos,self.nao_vistos)
        if not avisos:
            return f.paragrafo(x,y,'Nenhum alerta encontrado. Novos avisos vão aparecer aqui.',LARGURA)
        for aviso in avisos:
            id_=aviso['id']
            estado='Visto' if aviso['visto'] else 'Não visto'
            if aviso['estado']=='historico':
                estado+=' · somente histórico'
            elif aviso['estado']=='expirado':
                estado+=' · compromisso já passou'
            elif aviso['estado']=='adiado':
                estado+=' · adiado até '+datetime.fromtimestamp(aviso['proximo'], ZoneInfo(self.cfg['usuario']['fuso'])).strftime('%d/%m %H:%M')
            elif aviso['estado']=='pendente':
                estado+=' · aguardando envio (canais ou silêncio)'
            y=f.secao(x,y,aviso['titulo'],LARGURA)
            y=f.paragrafo(x,y,datetime.fromtimestamp(aviso['criado'], ZoneInfo(self.cfg['usuario']['fuso'])).strftime('%d/%m %H:%M')+' · '+estado,LARGURA,CINZA,1)+8
            y=f.paragrafo(x,y,aviso['texto'],LARGURA,BRANCO)+10
            if f.botao('ver_'+id_,x,y,160,'Marcar visto'):
                central.ver(id_)
            for i,(segundos,nome) in enumerate([(600,'10 minutos'),(3600,'Uma hora'),(86400,'Amanhã')]):
                if f.botao(id_+str(segundos),x+180+i*180,y,166,nome):
                    if segundos==86400:
                        agora=datetime.now(ZoneInfo(self.cfg['usuario']['fuso']))
                        segundos=int(((agora+timedelta(days=1)).replace(hour=9,minute=0,second=0)-agora).total_seconds())
                    central.adiar(id_,segundos)
            url=json.loads(aviso['payload']).get('url','')
            if url and urlparse(url).scheme in {'http','https'}:
                if f.botao('abrir_'+id_,x+740,y,150,'Abrir origem'):
                    webbrowser.open(url)
            y+=66
        return y

    def aba_backup(self,x,y):
        f=self.form
        y=f.secao(x,y,'Exportar backup',LARGURA)
        y=f.paragrafo(x,y,'Exporte suas configurações para um arquivo local. Sem credenciais, será necessário conectar as contas novamente. Com credenciais, o arquivo será criptografado com sua senha. O histórico de alertas e os resumos não são incluídos.',LARGURA,BRANCO)+12
        self.destino_backup=f.campo('destino_backup',x,y,880,getattr(self,'destino_backup',str(Path.home()/f'PixelDigest-backup-{datetime.now():%Y%m%d-%H%M%S}.json')))
        y+=46
        self.backup_segredos=f.alternar('backup_segredos',x,y,getattr(self,'backup_segredos',False),'Incluir credenciais e logins Google (exige senha)')
        y+=44
        if self.backup_segredos:
            y=f.paragrafo(x,y,'Guarde a senha separadamente. Não há recuperação da senha pelo app. O backup permite acesso às contas: não compartilhe.',LARGURA,AMARELO)+8
            self.senha_backup=f.campo('senha_backup',x,y,700,getattr(self,'senha_backup',''),secreto=True,dica='Pelo menos 12 caracteres')
            y+=50
        if f.botao('exportar_backup',x,y,280,'Exportar arquivo',VERDE):
            self.rodar('exportar_backup',backup.exportar,self.destino_backup,copy.deepcopy(self.cfg),dict(self.chaves),getattr(self,'senha_backup',''),self.backup_segredos)
        y=f.status(x,y+44,self.mensagens.get('exportar_backup'))+24
        y=f.secao(x,y,'Importar para revisão',LARGURA)
        y=f.paragrafo(x,y,'A importação substitui o rascunho das configurações. Revise os dados e use Salvar e aplicar para ativar. Credenciais e tokens atuais não são apagados ao importar um backup sem credenciais.',LARGURA)+12
        self.origem_backup=f.campo('origem_backup',x,y,620,getattr(self,'origem_backup',''),dica='Caminho completo do backup')
        if f.botao('escolher_backup',x+640,y,240,'Escolher arquivo'):
            from .settings import escolher_arquivo
            try:
                caminho=escolher_arquivo('Backup do PixelDigest')
                if caminho:
                    self.origem_backup=caminho
            except config.ConfigError as exc:
                self.mensagens['importar_backup']=(str(exc),VERMELHO)
        y+=48
        self.senha_importacao=f.campo('senha_importacao',x,y,700,getattr(self,'senha_importacao',''),secreto=True,dica='Senha, se o arquivo for criptografado')
        y+=50
        if f.botao('importar_backup',x,y,280,'Importar para revisão'):
            def pronto(resultado):
                self.cfg,segredos,self.tokens_importados=resultado
                self.backup_importado=True
                self.chaves.update(segredos)
                self.conexao_selecionada=None
                self.guardar_rascunho(forcar=True)
                self.senha_importacao=''
                return 'Backup carregado no rascunho. Revise e salve para aplicar.'
            self.rodar('importar_backup',backup.importar,self.origem_backup,self.senha_importacao,depois=pronto)
        return f.status(x,y+46,self.mensagens.get('importar_backup'))

    def regras_email(self,id_,con,x,y):
        f=self.form
        y=f.secao(x,y,'Regras pessoais desta conta',LARGURA)
        y=f.paragrafo(x,y,'Compare o endereço completo, o domínio ou um trecho do assunto. Ignorar tem prioridade sobre as outras regras. Avisar e destacar valem para novas mensagens; a primeira leitura continua silenciosa.',LARGURA)+10
        regras=con.setdefault('regras',[])
        for i,regra in enumerate(list(regras)):
            r=id_+'regra'+str(i)
            regra['campo']=f.opcoes(r+'campo',x,y,regra.get('campo','remetente'),[('remetente','Remetente'),('dominio','Domínio'),('assunto','Assunto contém')],280,3)
            y+=44
            regra['valor']=f.campo(r+'valor',x,y,550,regra.get('valor',''),dica='ex.: loja.com.br')
            if f.botao(r+'remover',x+580,y,240,'Remover regra',VERMELHO):
                regras.remove(regra)
            y+=48
            regra['acao']=f.opcoes(r+'acao',x,y,regra.get('acao','avisar'),[('avisar','Sempre avisar'),('ignorar','Ignorar alertas'),('destacar','Destacar e avisar')],280,3)
            y+=60
        if f.botao(id_+'nova_regra',x,y,240,'Adicionar regra') and len(regras)<30:
            regras.append({'campo':'remetente','valor':'','acao':'avisar'})
        return y+56

    def estado_conexao(self,emp,con,x,y):
        f=self.form
        fontes=getattr(getattr(self.app,'motor',None),'fontes',[])
        fonte=next((s for s in fontes if s.conector.tipo==con['tipo'] and s.conector.empresa==emp['nome']
                    and s.conector.opcoes.get('conta')==con.get('conta')
                    and s.conector.opcoes.get('token_env')==con.get('token_env')),None)
        if fonte:
            sucesso=getattr(fonte,'ultimo_sucesso',None)
            tentativa=getattr(fonte,'ultima_tentativa',None)
            estado='Última sincronização: '+(sucesso.strftime('%d/%m %H:%M') if sucesso else 'aguardando primeira coleta')
            y=f.paragrafo(x,y,estado,LARGURA,VERDE if sucesso else CINZA)+6
            if fonte.erro:
                y=f.paragrafo(x,y,'Falha: '+fonte.erro+' · use o login ou teste abaixo para reconectar.',LARGURA,AMARELO)+6
            elif tentativa:
                y=f.paragrafo(x,y,'Próxima verificação automática em até '+str(max(0,int((fonte.proxima-time.time())/60)))+' min.',LARGURA,CINZA,1)+6
        else:
            y=f.paragrafo(x,y,'Conexão ainda não ativada no motor. Salve e aplique para iniciar a coleta.',LARGURA,CINZA)+8
        return y+10

    def _chaves_todoist(self,id_,emp,con,x,y):
        f=self.form
        y=f.paragrafo(x,y,'No Todoist, copie o token em Configurações > Integrações > Desenvolvedor. O PixelDigest consulta tarefas; não conclui nem altera sua conta.',LARGURA,BRANCO)+12
        self._segredo(id_,con,'token',x,y,880,'Token pessoal Todoist','Cole o token da sua conta')
        y+=78
        f.texto(x,y,'ID do projeto (opcional; vazio acompanha todos)')
        con['projeto_id']=f.campo(id_+'projeto',x,y+28,700,con.get('projeto_id',''))
        return y+82

    def telegram_config(self,x,y):
        from .. import telegram
        f,n,ch=self.form,self.cfg['notificacoes'],self.chaves
        y=f.secao(x,y,'Telegram',LARGURA)
        n['telegram']=f.alternar('telegram_ativo',x,y,n.get('telegram',False),'Receber avisos no Telegram, com botões de visto e adiar')
        y+=44
        if not n['telegram']:return y
        y=f.paragrafo(x,y,'Crie um bot dedicado pelo BotFather e cole o token. Abra o bot no Telegram e envie /start. Depois clique em Encontrar meu chat. Só o chat privado escolhido poderá controlar seus avisos.',LARGURA)+10
        ch['TELEGRAM_BOT_TOKEN']=f.campo('telegram_token',x,y,880,ch.get('TELEGRAM_BOT_TOKEN',''),secreto=True,dica='Token do BotFather')
        y+=50
        if f.botao('telegram_chat_buscar',x,y,300,'Encontrar meu chat'):
            def pronto(chats):
                self.dados['telegram_chats']=chats
                if len(chats)==1:ch['TELEGRAM_CHAT_ID']=chats[0][0]
                return 'Escolha seu chat abaixo.' if chats else 'Envie /start ao bot no Telegram e tente novamente.'
            self.rodar('telegram_chat_buscar',telegram.descobrir_chats,ch['TELEGRAM_BOT_TOKEN'],depois=pronto)
        y=f.status(x,y+44,self.mensagens.get('telegram_chat_buscar'))+10
        chats=self.dados.get('telegram_chats',[])
        if chats:
            ch['TELEGRAM_CHAT_ID']=f.opcoes('telegram_chat',x,y,ch.get('TELEGRAM_CHAT_ID',''),chats,280,3)
            y+=42*((len(chats)+2)//3)+12
        f.texto(x,y,'ID do seu chat privado (também pode ser informado manualmente)')
        ch['TELEGRAM_CHAT_ID']=f.campo('telegram_chat_manual',x,y+28,700,ch.get('TELEGRAM_CHAT_ID',''))
        y+=80
        if f.botao('telegram_testar',x,y,280,'Enviar teste para meu chat'):
            self.rodar('telegram_testar',telegram.chamar,ch['TELEGRAM_BOT_TOKEN'],'sendMessage',telegram.payload(ch['TELEGRAM_CHAT_ID'],'PixelDigest','As notificações do Telegram estão funcionando.'))
        return f.status(x,y+44,self.mensagens.get('telegram_testar'))+18

    def aba_atualizacoes(self,x,y):
        from .. import atualizacoes
        from ..version import __version__,REPOSITORIO
        f=self.form
        y=f.secao(x,y,'PixelDigest '+__version__,LARGURA)
        y=f.paragrafo(x,y,'Consulte novas versões no seu fork. O app só acessa o GitHub ao clicar; o download confere o SHA-256 da release. Atualizações não são instaladas automaticamente e seus dados ficam separados da instalação.',LARGURA,BRANCO)+18
        if f.botao('atualizacao_verificar',x,y,280,'Verificar nova versão'):
            def pronto(release):
                self.dados['release']=release
                return 'Nova versão: '+release['tag'] if release['nova'] else 'Você já tem esta versão ou uma mais recente.'
            self.rodar('atualizacao_verificar',atualizacoes.consultar,depois=pronto)
        if f.botao('releases_github',x+300,y,280,'Abrir releases no GitHub'):
            webbrowser.open(f'https://github.com/{REPOSITORIO}/releases')
        y=f.status(x,y+46,self.mensagens.get('atualizacao_verificar'))+16
        release=self.dados.get('release')
        if release:
            y=f.secao(x,y,'Novidades de '+release['tag'],LARGURA)
            y=f.paragrafo(x,y,release['notas'][:1800] or 'Sem notas de versão.',LARGURA)+18
            if f.botao('atualizacao_baixar',x,y,340,'Baixar instalador verificado'):
                def pronto_download(caminho):
                    self.dados['instalador']=caminho
                    return 'Download conferido. Feche o app e execute: '+caminho
                self.rodar('atualizacao_baixar',atualizacoes.baixar,release,depois=pronto_download)
            y=f.status(x,y+46,self.mensagens.get('atualizacao_baixar'))+12
        if self.dados.get('instalador'):
            y=f.paragrafo(x,y,'O instalador preserva seu perfil. Antes de atualizar, você também pode exportar um backup pela aba Backup.',LARGURA)+10
            if f.botao('abrir_downloads',x,y,280,'Abrir pasta do instalador'):
                from ..desktop import abrir_pasta
                abrir_pasta(str(Path(self.dados['instalador']).parent))
            y+=50
        return y

    def presets_widgets(self,x,y):
        import pygame
        from .widget_modelos import desenhar
        f=self.form
        y=f.secao(x,y,'Conjuntos prontos',LARGURA)
        nome=self.dados.get('preset_widget','minimalista')
        nome=f.opcoes('preset_widget',x,y,nome,[(k,v[0]) for k,v in widgets_desktop.PRESETS.items()],280,3)
        self.dados['preset_widget']=nome
        y+=50
        descricao=' · '.join(dict(widgets_desktop.MODELOS)[t] for t,_,_ in widgets_desktop.PRESETS[nome][1])
        y=f.paragrafo(x,y,descricao,LARGURA)+12
        self.dados['substituir_widgets']=f.alternar('substituir_widgets',x,y,self.dados.get('substituir_widgets',False),'Substituir meu conjunto atual (desligado: adicionar ao que já existe)')
        y+=44
        if f.botao('preset_aplicar',x,y,280,'Aplicar ao rascunho',VERDE):
            try:
                widgets_desktop.aplicar_preset(self.cfg,nome,self.dados['substituir_widgets'])
                self.mensagens['widgets']=('Conjunto preparado. Salve e aplique para ativar.',VERDE)
                self.guardar_rascunho(forcar=True)
            except config.ConfigError as exc:
                self.mensagens['widgets']=(str(exc),VERMELHO)
        if f.botao('preset_previa',x+300,y,280,'Mostrar / ocultar prévia'):
            self.dados['preset_previa_on']=not self.dados.get('preset_previa_on',False)
        y+=50
        if self.dados.get('preset_previa_on'):
            from types import SimpleNamespace
            from ..sistema import Medidas
            motor=getattr(self.app,'motor',None) or SimpleNamespace(cfg=self.cfg,sistema=SimpleNamespace(medidas=Medidas()),clima=None,resumo=None)
            for i,(tipo,_,_) in enumerate(widgets_desktop.PRESETS[nome][1]):
                img=desenhar(widgets_desktop.novo(tipo),motor)
                escala=min(270/img.get_width(),160/img.get_height())
                img=pygame.transform.scale(img,(int(img.get_width()*escala),int(img.get_height()*escala)))
                f.tela.blit(img,(x+(i%3)*300,y+(i//3)*180-f.desloc))
            y+=180*((len(widgets_desktop.PRESETS[nome][1])+2)//3)
        return y+12
