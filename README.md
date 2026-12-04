# Well Done · Desktop (Windows)

Aplicações Windows (.exe) da **Gestão**, da **Central de Publicações** e do **Portal**. Cada `.exe` abre o respectivo site numa janela própria, com ícone Well Done.

## Obter o .exe
1. No GitHub, abra **Actions → Gerar .exe → Run workflow**.
2. Ao fim de ~5 minutos, abra a execução e descarregue em **Artifacts → WellDone** o ficheiro `WellDone.exe` (portátil, sem instalação).
3. Para versões fixas, crie uma etiqueta `v1.0.0`; o `.exe` fica em **Releases**.

Ao abrir, aparece o Portal, com os cartões da Central e da Gestão e o acesso offline. No menu **Sistemas** muda-se a qualquer momento (Ctrl+1/2/3).

## Modo offline (Gestão)
Menu **Sistemas → Modo offline** (Ctrl+Shift+O). Abra-o **uma vez com internet** para ficar guardado; depois funciona sem rede e envia os registos quando a ligação voltar.

## Endereços
Estão em `src/sites.js`. Sem gerar de novo, pode criar `%APPDATA%\WellDone\sites.json`, por exemplo `{"portal":"https://endereco"}`.

## Windows SmartScreen
Como o programa não tem assinatura digital paga, o Windows pode avisar «Windows protegeu o seu PC». Clique em **Mais informações → Executar mesmo assim**.
