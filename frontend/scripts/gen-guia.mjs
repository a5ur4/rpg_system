// Copia para o app o guia do jogador, o resumo de regras, a atribuição do SRD e o aviso de
// material não oficial (os dois últimos de NOTICE.md):
// a imagem Docker do site só enxerga frontend/.
import { existsSync, readFileSync, writeFileSync } from "node:fs";

const ler = (caminho) => readFileSync(new URL(`../../${caminho}`, import.meta.url), "utf8");
const destino = new URL("../src/lib/guia.ts", import.meta.url);

// Os dois parágrafos depois do título: a atribuição, palavra por palavra, e o aviso.
const [, atribuicao, aviso] = ler("NOTICE.md")
  .split(/\n\s*\n/)
  .map((paragrafo) => paragrafo.trim());
const gerado =
  "/* Gerado de docs/guia-do-jogador.md, docs/resumo-de-regras.md e NOTICE.md. Não edite: rode `pnpm gen:guia`. */\n" +
  `export const GUIA = ${JSON.stringify(ler("docs/guia-do-jogador.md"))};\n` +
  `export const RESUMO = ${JSON.stringify(ler("docs/resumo-de-regras.md"))};\n` +
  `export const ATRIBUICAO = ${JSON.stringify(atribuicao)};\n` +
  `export const AVISO = ${JSON.stringify(aviso)};\n`;

if (process.argv.includes("--check")) {
  if (!existsSync(destino) || readFileSync(destino, "utf8") !== gerado) {
    console.error("Guia do app desatualizado. Rode: cd frontend && pnpm gen:guia");
    process.exit(1);
  }
  console.log("Guia do app em dia.");
} else {
  writeFileSync(destino, gerado);
  console.log(`Gravado: ${destino.pathname}`);
}
