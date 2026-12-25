// O link é /convite#CODIGO.SEGREDO. O que vem depois do # não vai para o servidor nem para
// registro nenhum: esta página o troca por um cookie e tira da barra de endereço.
"use strict";

(async () => {
  const dizer = (texto) => {
    document.querySelector("[role=status]").textContent = texto;
  };
  const [codigo, convite] = location.hash.slice(1).split(".");
  if (!codigo || !convite) {
    // Sem segredo: quem já entrou segue; os outros veem a página neutra.
    location.replace("/");
    return;
  }
  history.replaceState(null, "", "/convite");
  try {
    const resposta = await fetch("/api/externo/convite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ convite }),
    });
    if (resposta.ok) location.replace(`/entrar?codigo=${encodeURIComponent(codigo)}`);
    else if (resposta.headers.get("X-Cripta-Fora") === "mesa-comecou")
      dizer("A mesa começou: use o Wi-Fi.");
    else if (resposta.status === 429) dizer("Muitas tentativas. Espere alguns minutos.");
    else if (resposta.status === 401) dizer("Este convite não vale mais. Peça um link novo.");
    else dizer("Não deu para abrir o convite. Abra o link de novo daqui a pouco.");
  } catch {
    dizer("Sem conexão. Confira a internet e abra o link de novo.");
  }
})();
