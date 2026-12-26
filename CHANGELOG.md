# Mudanças

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e as versões, o
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [1.0.0]

### Adicionado

- A aventura **A Cripta do Último Juramento**, para uma sessão de D&D 5e (SRD 5.2.1) com
  personagens de nível 2: roteiro, salas, monstros, NPCs, mapas, seis heróis prontos, guia do
  jogador e resumo de regras.
- Ficha no celular: montagem passo a passo ou herói pronto, cálculo no servidor, PV, magias,
  itens, condições e dados físicos ou virtuais.
- Painel do mestre: condução por sala, combate com iniciativa, dano em vários alvos, desfazer,
  cronômetro, imagens, monstros e NPCs editáveis.
- Telão: espera com QR code, cenários, imagens, mapa revelado por área e combate.
- Tempo real por WebSocket, com reconexão.
- Segredos do mestre filtrados no servidor.
- Backup e restauração em um arquivo ZIP.
- Material para imprimir em PDF (A4).
- Link temporário para os jogadores montarem a ficha de casa, pelo Tailscale Funnel.
- `scripts/jogar.sh`: sobe o jogo com ou sem Docker, copia os dados, impede a suspensão do
  computador, zera a sessão e volta a uma cópia.
- `scripts/check.sh`, o mesmo que o CI roda, confere também os tipos do backend com o Pyright.
