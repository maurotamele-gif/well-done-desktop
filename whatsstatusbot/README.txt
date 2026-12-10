WhatsStatusBot v1.15.1 — Well Done | Status do WhatsApp

NOVO NA v1.15.1
- Mudar a cor (✦) ou o tema (☾) passa a ser imediato, como na Gestão: as cores são trocadas nos
  elementos existentes (6x mais rápido) e a janela fica «congelada» durante a troca — sem ficar
  em branco nem desenhar aos bocados.


NOVO NA v1.15.0
- Barra no topo com os mesmos botões da Gestão:
  ✦ Aparência — cor de destaque (vermelho, dourado, azul, violeta, verde) e cor do menu lateral
    (automático, vermelho, branco, preto). Aplica-se logo, sem reiniciar.
  ☾ Tema — automático → escuro → claro.


NOVO NA v1.14.0
- FOTOS QUE SAEM JUNTAS: dentro da pasta dos aleatórios, ponha as fotos de um par (ou mais) numa
  subpasta. A subpasta conta como UM aleatório: as fotos saem na mesma publicação, pela ordem do
  nome, e a subpasta inteira passa para Publicados. Botão «Novo grupo» em Conteúdos.
  (Máximo 10 ficheiros por grupo.)


NOVO NA v1.13.0
- SUSPENDER DEPOIS DE PUBLICAR: 2 minutos depois de cada publicação agendada, se ninguém estiver
  a usar o PC, avisa («suspende em 30 segundos») e suspende. Mexer no rato cancela. Não suspende
  se faltar pouco para outro horário ou se houver horários por recuperar. Opção em Energia.
  Os lembretes da Central (15 e 5 min antes) avisam para ligar o portátil no horário seguinte.


NOVO NA v1.12.0
- CORRIGIDO: as actualizações automáticas descarregavam mas o instalador não corria
  (aspas mal formadas no comando). Esta versão tem de ser instalada à mão UMA vez;
  daí em diante actualiza-se sozinha. Cada versão é agora testada no GitHub com uma
  instalação silenciosa antes de ser publicada.
- LEMBRETES no WhatsApp 15 e 5 minutos antes de cada horário, enviados pela Central de
  Publicações só quando o portátil NÃO está disponível (desligado, suspenso, sem Internet
  ou agendamento parado). O programa envia um «sinal de vida» à Central a cada minuto.
- RECUPERAÇÃO: se o PC estava desligado/suspenso à hora de um horário, ao voltar a ligar
  publica-o no mesmo dia (até 3 tentativas). Opção na Agenda.


NOVO NA v1.11.0
- AVISOS POR WHATSAPP através da Gestão (a mesma ligação da Central de Publicações):
  status publicado, horário falhado (com o motivo) e resumo do dia.
  Página «Avisos»: endereço da Gestão + chave de integração (GESTAO_KEY da Central no Railway),
  guardada cifrada com o Windows. Botão «Enviar aviso de teste».
  Destinatários: Gestão → Administração → Avisos WhatsApp, tipos «Central: publicação feita com
  sucesso» e «Central: publicação falhou ou ficou parcial».


NOVO NA v1.10.0 (versão PRO)
- Mensagens de confirmação no canto (como na Central e na Gestão) em todas as acções.
- Histórico profissional: tabela de publicações (Publicado / Por confirmar / Não publicado),
  filtros, estatísticas (hoje, 7 dias, taxa de sucesso) e exportação para Excel (CSV).
- Alertas: aviso quando um horário fica por publicar (com o motivo) e resumo no fim do dia.
- WhatsApp: abre-o sozinho se estiver fechado; espera até 60 s por vídeos grandes; fecha
  rascunhos presos; funciona em inglês e em português. Estado do WhatsApp no menu lateral.
- Atalhos: Ctrl+S guardar · Ctrl+1…6 páginas · F5 actualizar.
- Erros inesperados ficam em Logs\erros.txt; o histórico técnico roda ao chegar aos 2 MB.


NOVO NA v1.9.10
- Vídeos fixos: um para cada dia — Seg, Ter, Qua, Qui, Sex, Sáb (Conteúdos). Repete todas
  as semanas; ao domingo não se publica. O vídeo de sábado da v1.9.9 passa para o campo «Sáb».


NOVO NA v1.9.9
- ACTUALIZAÇÕES AUTOMÁTICAS: o programa procura versões novas no GitHub (1 min depois de abrir
  e a cada 6 horas), descarrega-as e instala-as sozinho quando não há publicação a decorrer nem
  nos 15 minutos seguintes. Fecha, actualiza e volta a abrir na bandeja. Página «Actualizações».
- Só a cópia instalada com o WhatsStatusBot-Setup.exe se actualiza sozinha (a portátil só avisa).
- Cada versão fica em github.com/maurotamele-gif/well-done-desktop/releases.


NOVO NA v1.9.8
- Vídeos fixos em ROTAÇÃO: até 6 vídeos (Conteúdos). O horário «Fixo» publica um por dia,
  pela ordem, e recomeça. Se um dia falhar, no dia seguinte sai o que ficou por publicar.
- Vídeo de SÁBADO: ao sábado publica esse vídeo em vez da rotação.
- DIAS DE PUBLICAÇÃO (Agenda): por defeito segunda a sábado; ao domingo não se publica nada.
- Conteúdos mostra os próximos 7 dias (qual vídeo sai em cada dia).
- O Painel mostra qual é o vídeo fixo de hoje.


NOVO NA v1.9.6
- Ícone próprio: logótipo Well Done com um balão verde de mensagem (no .exe, na barra de tarefas,
  na barra de título e junto ao relógio), para não confundir com o outro sistema.
- Ao clicar em «Testar publicação» ou «Testar acordar» aparece uma janela a confirmar a hora do teste.
- Notificações do Windows (junto ao relógio): status publicado, falha, ecrã bloqueado, resultado dos testes.
- Se o PC for suspenso no modo «Sempre ligado», o programa avisa ao voltar (histórico + notificação).
- Teste de publicação atrasado mais de 2 min (PC suspenso) já não é executado: é marcado como falhado.


NOVO NA v1.9.5
- Novo aspecto, igual ao da Central de Publicações: menu lateral (Painel, Conteúdos, Agenda,
  Histórico, Energia), tema Escuro/Claro/Auto, tipo de letra Inter, logótipo Well Done
  (também no .exe e no ícone junto ao relógio).
- Painel com resumo: estado, próxima publicação, aleatórios disponíveis, energia,
  plano de hoje (Publicado / Agendado / Não publicado) e actividade recente.
- Modo de energia «Sempre ligado» (por defeito): para portáteis com Modern Standby (S0),
  que não podem ser acordados por programas. Ligado à corrente o PC não suspende,
  nem com a tampa fechada; o ecrã apaga-se e o programa acende-o para publicar.
- O programa detecta o tipo de suspensão do PC (página Energia).
- «Testar publicação daqui a 3 min»: para confirmar que publica com a tampa fechada.
- Teste de acordar corrigido: só diz OK se o PC acordar sozinho à hora marcada.

USO DIÁRIO (modo Sempre ligado)
1. Energia > Configurar Windows (uma vez).
2. Deixe o portátil ligado à corrente, com o WhatsApp aberto. Pode fechar a tampa.
3. Não use Iniciar > Energia > Suspender nem Encerrar.
4. Faltas de corrente: na bateria o Windows volta ao comportamento normal (pode suspender).

(Histórico das versões anteriores abaixo.)

CORRECÇÕES v1.9.4
- Botões "Escolher" já não bloqueiam o programa (a janela de escolha abre numa
  thread própria, compatível com o pywinauto).
- A janela ajusta-se ao tamanho do ecrã; o painel da esquerda tem barra de deslocamento.
- Pastas dentro da pasta do programa são guardadas como caminhos relativos:
  pode mover a pasta do programa sem estragar a configuração.

(Histórico da v1.9.3 abaixo.)

NOVO NA v1.9.3 — PUBLICAR COM O PC SUSPENSO
- O programa acorda o PC da suspensão 3 minutos antes de cada horário, publica e,
  se ninguém mexer no rato/teclado durante 2 minutos, volta a suspender o PC.
- Perto de cada horário (3 min antes até ao fim da tolerância) o PC não entra em suspensão.
- Se o ecrã estiver bloqueado, o programa avisa no histórico e tenta de novo.
- Novo painel ENERGIA na janela:
    • Acordar o PC da suspensão para os horários
    • Voltar a suspender depois de publicar
    • Configurar Windows  (activa o acordar e desliga a palavra-passe ao acordar)
    • Testar acordar (2 min)

CONFIGURAÇÃO (fazer uma vez)
1. Abra o programa e clique em "Configurar Windows" (painel ENERGIA).
2. Confirme em Definições > Contas > Opções de início de sessão:
   "Se esteve ausente, quando é que o Windows deve exigir novo início de sessão?" = Nunca.
   (Se usar PIN/Windows Hello e a opção não aparecer, pode ser preciso desactivar
    "Para maior segurança, permitir apenas o início de sessão Windows Hello".)
3. Clique em "Testar acordar (2 min)" e suspenda o PC logo a seguir
   (Iniciar > Energia > Suspender). Volte depois e leia o Histórico:
   "TESTE OK" e "ecrã desbloqueado" = está tudo pronto.

USO DIÁRIO
- No fim do dia: Iniciar > Energia > SUSPENDER (não "Encerrar"). Deixe o WhatsApp aberto.
- NÃO bloqueie com Windows+L antes de suspender.
- Portátil: deixe ligado à corrente e de preferência com a tampa aberta
  (ou em Opções de energia: "Ao fechar a tampa" = Suspender, nunca "Encerrar").
- O PC desligado ("Encerrar") ou sem corrente NÃO pode ser acordado.
- Alguns portáteis recentes ("Modern Standby"/S0) podem não obedecer ao acordar.
  O "Testar acordar" mostra se o seu PC funciona.


CORRECÇÕES v1.9.2
- .exe: config.json, Logs, Conteudos e Publicados ficam junto do WhatsStatusBot.exe
  (antes iam parar à pasta _internal).
- .exe: o arranque com o Windows regista o próprio WhatsStatusBot.exe.
- Horários: tolerância de 10 minutos. Se às 13:00 o PC estiver ocupado, publica até 13:09.
  Se falhar ANTES do envio (WhatsApp fechado, botão não encontrado), tenta de novo a cada 2 min
  dentro da tolerância. Valores ajustáveis em config.json: grace_minutes e retry_minutes.
- Sem duplicados: se 'Send' foi clicado mas sem confirmação, o horário NÃO é repetido nesse dia
  (verifique o Status manualmente). O aleatório nesse caso não é movido.
- Aleatório publicado é marcado como concluído antes de mover, para nunca repetir.
- Só pode haver uma cópia aberta (evita publicar duas vezes).
- Aceita a janela "WhatsApp Beta" ou "WhatsApp".
- Mais estável: as threads já não mexem directamente na janela (Tkinter).
- Não permite duas publicações manuais ao mesmo tempo (duplo clique).
- requirements.txt reduzido ao necessário (o .exe fica mais pequeno).

COMPILAR O .EXE
1. Dê duplo clique em build_exe.bat (precisa de Python instalado e Internet).
2. O resultado fica em dist\WhatsStatusBot\WhatsStatusBot.exe
3. Para levar para outro PC, copie/comprima a pasta dist\WhatsStatusBot INTEIRA
   (o .exe não funciona sem a pasta _internal ao lado).
4. Para actualizar uma instalação existente sem perder conteúdos e histórico:
   substitua apenas WhatsStatusBot.exe e a pasta _internal.


NOVIDADES
- Bandeja do sistema (System Tray): fechar a janela com X mantém o programa activo.
- Menu da bandeja: Abrir, Iniciar/Parar Agendamento, Publicar Fixo, Publicar Aleatório e Sair.
- Arranque automático com o Windows (opcional).
- Início automático do agendamento (opcional; activo por defeito).
- O contador de aleatórios actualiza automaticamente.
- O ficheiro fixo é excluído da selecção aleatória caso esteja dentro da mesma pasta.
- Mantém a lógica validada de confirmação da publicação antes de mover conteúdos aleatórios.

MODELO PADRÃO
08:00 — Fixo
13:00 — Aleatório
18:00 — Aleatório

REGRAS
- Fixo: reutiliza o mesmo ficheiro e NÃO o move para Publicados.
- Aleatório: selecciona um ficheiro disponível; só depois da confirmação no WhatsApp é movido para Publicados.
- Se a publicação falhar, o aleatório não é movido.
- O estado diário dos slots fica em Logs/scheduler_state.json.
- O histórico fica em Logs/historico.txt.

ARRANQUE COM WINDOWS
1. Marque “Iniciar automaticamente com o Windows”.
2. O programa será registado no perfil do utilizador e arrancará minimizado na bandeja.
3. Pode retirar a marca para desactivar.

FUNCIONAMENTO EM SEGUNDO PLANO
- O WhatsStatusBot pode permanecer minimizado na bandeja.
- O computador deve estar ligado.
- O WhatsApp Desktop (Beta ou normal) deve estar aberto, com sessão iniciada e em INGLÊS
  (o programa procura os botões "Status", "Photo and video" e "Send 1 selected").
- Para sair completamente, use “Sair” no menu da bandeja.

NOTA
A agenda verifica os horários em tempo real. Um horário só é publicado dentro da tolerância (10 min por defeito);
se o PC estiver desligado ou suspenso nesse período, esse horário é perdido nesse dia.

EXECUÇÃO
Abra PowerShell na pasta e execute:
python app.py

REQUISITOS
Python 3.10+ recomendado. As dependências constam de requirements.txt.
