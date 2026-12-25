import type { NextConfig } from "next";

// Faixas de IP privadas e nomes `.local`: os celulares abrem pelo IP do computador.
const faixa172 = Array.from({ length: 16 }, (_, i) => `172.${16 + i}.*.*`);

// `scripts/imprimir.sh` sobe um `next dev` próprio, sem disputar a pasta com outro.
const pastaPropria = process.env.NEXT_DIST_DIR;

const config: NextConfig = {
  ...(pastaPropria && {
    distDir: pastaPropria,
    typescript: { tsconfigPath: "tsconfig.impressos.json" },
  }),
  allowedDevOrigins: ["*.local", "192.168.*.*", "10.*.*.*", ...faixa172],
  // Sem isto o `next dev` cria um AGENTS.md no projeto.
  agentRules: false,
  // O selo do modo de desenvolvimento cobriria a barra de abas no celular.
  devIndicators: false,
  experimental: { agentUpgrade: false },
  // Só a imagem Docker pede o servidor enxuto; `next start` não funciona com ele.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
};

export default config;
