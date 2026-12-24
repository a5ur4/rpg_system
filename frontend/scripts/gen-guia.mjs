// Copia docs/guia-do-jogador.md para o app: a imagem Docker do site só enxerga frontend/.
import { existsSync, readFileSync, writeFileSync } from "node:fs";

const origem = new URL("../../docs/guia-do-jogador.md", import.meta.url);
const destino = new URL("../src/lib/guia.ts", import.meta.url);

const texto = readFileSync(origem, "utf8");
const gerado = `/* Gerado de docs/guia-do-jogador.md. Não edite: rode \`pnpm gen:guia\`. */\nexport const GUIA = ${JSON.stringify(texto)};\n`;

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
