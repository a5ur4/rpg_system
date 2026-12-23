// Gera `src/lib/api/tipos.ts` a partir dos schemas Pydantic do backend.
//   pnpm gen:types          grava o arquivo
//   pnpm gen:types --check  falha se o arquivo estiver desatualizado
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const backend = fileURLToPath(new URL("../../backend", import.meta.url));
const destino = fileURLToPath(new URL("../src/lib/api/tipos.ts", import.meta.url));

const esquema = JSON.parse(
  execFileSync("uv", ["run", "--frozen", "python", "-m", "app.schemas.exportar"], {
    cwd: backend,
    encoding: "utf8",
    maxBuffer: 16 * 1024 * 1024,
  }),
);

// O Pydantic põe `title` em cada campo, e `default` ou `description` ao lado de um
// `$ref`. Nos dois casos o gerador criaria tipos repetidos (Id1, Nivel1...).
function limpar(no) {
  if (Array.isArray(no)) return no.map(limpar);
  if (no === null || typeof no !== "object") return no;
  if (typeof no.$ref === "string") return { $ref: no.$ref };
  return Object.fromEntries(
    Object.entries(no)
      .filter(([chave, valor]) => !(chave === "title" && typeof valor === "string"))
      .map(([chave, valor]) => [chave, limpar(valor)]),
  );
}

const limpo = limpar(esquema);
for (const [nome, definicao] of Object.entries(limpo.$defs)) definicao.title = nome;

const gerado = await compile({ ...limpo, title: "Contratos" }, "Contratos", {
  additionalProperties: false,
  ignoreMinAndMaxItems: true,
  bannerComment:
    "/* Gerado dos schemas Pydantic (backend/app/schemas). Não edite: rode `pnpm gen:types`. */",
});

if (process.argv.includes("--check")) {
  if (!existsSync(destino) || readFileSync(destino, "utf8") !== gerado) {
    console.error("Tipos TypeScript desatualizados. Rode: cd frontend && pnpm gen:types");
    process.exit(1);
  }
  console.log("Tipos TypeScript em dia.");
} else {
  mkdirSync(dirname(destino), { recursive: true });
  writeFileSync(destino, gerado);
  console.log(`Gravado: ${destino}`);
}
