# Well Done · Desktop (Windows)

Aplicações Windows (.exe) da **Gestão**, da **Central de Publicações** e do **Portal**. Cada `.exe` abre o respectivo site numa janela própria, com ícone Well Done.

## Obter o .exe
1. No GitHub, abra **Actions → Gerar .exe → Run workflow**.
2. Ao fim de ~5 minutos, abra a execução e descarregue em **Artifacts → WellDone** o dois ficheiros:
   - **`WellDone-Setup.exe`** (recomendado): instala em 2 segundos, cria o atalho no Ambiente de trabalho e no Menu Iniciar e permite **afixar na barra de tarefas**.
   - `WellDone-Portatil.exe`: corre sem instalar, mas o Windows não deixa afixá-lo de forma fiável.
3. Para versões fixas, crie uma etiqueta `v1.0.0`; o `.exe` fica em **Releases**.

Ao abrir, aparece o Portal, com os cartões da Central e da Gestão e o acesso offline. No menu **Sistemas** muda-se a qualquer momento (Ctrl+1/2/3).

## Modo offline (Gestão)
Menu **Sistemas → Modo offline** (Ctrl+Shift+O). Abra-o **uma vez com internet** para ficar guardado; depois funciona sem rede e envia os registos quando a ligação voltar.

## Endereços
Estão em `src/sites.js`. Sem gerar de novo, pode criar `%APPDATA%\WellDone\sites.json`, por exemplo `{"portal":"https://endereco"}`.

## Windows SmartScreen
Como o programa não tem assinatura digital paga, o Windows pode avisar «Windows protegeu o seu PC». Clique em **Mais informações → Executar mesmo assim**.

## WhatsStatusBot (status do WhatsApp)
Programa Windows que publica os status do WhatsApp da Well Done nos horários marcados. Código em `whatsstatusbot/`.

1. No GitHub, abra **Actions → Gerar WhatsStatusBot → Run workflow**.
2. Ao fim de ~5 minutos, abra a execução e descarregue **Artifacts → WhatsStatusBot**:
   - **`WhatsStatusBot-Setup.exe`** (recomendado): instala sem administrador, cria o atalho «Well Done WhatsStatusBot» no Ambiente de trabalho e no Menu Iniciar. Não precisa de Python.
   - `WhatsStatusBot-Portatil.zip`: a mesma aplicação, sem instalar.
3. As actualizações mantêm a configuração, o histórico e os conteúdos. Na primeira instalação, a configuração de `C:\WhatsStatusBot` é importada automaticamente.
4. Cada alteração em `whatsstatusbot/` gera sozinha uma Release `whatsstatusbot-vX.Y.Z` (versão do `installer.iss`). O programa instalado procura estas Releases e **actualiza-se sozinho**. Para lançar uma versão nova, aumente a versão em `installer.iss`, `version_info.txt` e `src/interface.py`.

