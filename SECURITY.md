# Segurança

## Como relatar uma falha

Use o aviso privado de vulnerabilidades do GitHub: aba **Security** do repositório →
**Report a vulnerability**
(<https://github.com/a5ur4/rpg_system/security/advisories/new>). Não abra issue pública.

Diga o que dá para fazer, como reproduzir e em que versão. Não mande senhas, PINs, links ou
dados de uma mesa de verdade.

Só a versão mais recente recebe correções.

## Para o que o app foi feito

O app foi feito para a rede local de quem confia nos aparelhos conectados, em HTTP, com o
computador do mestre como servidor.

- Não exponha as portas 3000 e 8000 na internet.
- O `/ws` limita o tamanho das mensagens, o prazo para entrar e as conexões sem login
  ([limites](docs/api.md#tempo-real-ws)). Isso contém um aparelho com defeito ou abusado; não
  é defesa contra um ataque de dentro da rede.
- O único acesso de fora previsto é o link temporário das fichas, que passa pelo portão
  (`portao/`) e pelo Tailscale Funnel: veja
  [docs/arquitetura.md](docs/arquitetura.md#acesso-externo).
- `data/` e `backups/` guardam a senha do mestre e os hashes dos PINs: trate como segredo.
- Cada login vale 7 dias. Trocar `SENHA_MESTRE` (e reiniciar) encerra as sessões do mestre:
  faça isso se a senha ou o aparelho dele caiu em outras mãos.
