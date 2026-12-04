# Well Done · Desktop (Windows)

Aplicações Windows (.exe) da **Gestão**, da **Central de Publicações** e do **Portal**. Cada `.exe` abre o respectivo site numa janela própria, com ícone Well Done.

## Obter os .exe
1. No GitHub, abra **Actions → Gerar .exe → Run workflow**.
2. Ao fim de ~5 minutos, abra a execução e descarregue em **Artifacts**: `WellDone-gestao`, `WellDone-central`, `WellDone-portal` (cada um contém um `.exe` portátil, sem instalação).
3. Para publicar versões fixas, crie uma etiqueta `v1.0.0`; os `.exe` ficam em **Releases**.

## Modo offline (Gestão)
Menu **Aplicação → Modo offline** (Ctrl+Shift+O). Abra-o **uma vez com internet** para ficar guardado; depois funciona sem rede e envia os registos quando a ligação voltar.

## Endereços
Estão em `src/sites.js`. Se mudarem, altere ali e gere de novo.

## Windows SmartScreen
Como o programa não tem assinatura digital paga, o Windows pode avisar «Windows protegeu o seu PC». Clique em **Mais informações → Executar mesmo assim**.
