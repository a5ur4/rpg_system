// Desenha o mapa da cripta (original) em content/mapas/, nas versões do mestre e dos
// jogadores. A dos jogadores é montada sem as camadas secretas: nada fica só escondido.
//
//   pnpm gen:mapa          grava os SVGs e a imagem do telão (precisa do Chromium do Playwright)
//   pnpm gen:mapa --check  confere se os SVGs gravados estão em dia
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const PASTA = new URL("../../content/mapas/", import.meta.url);

const rect = (x, y, l, a, extra = "") => `<rect x="${x}" y="${y}" width="${l}" height="${a}" ${extra}/>`;
const circ = (x, y, r, extra = "") => `<circle cx="${x}" cy="${y}" r="${r}" ${extra}/>`;
const linha = (x1, y1, x2, y2, extra = 'stroke="#000" stroke-width="3"') =>
  `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" ${extra}/>`;
const texto = (x, y, t, tamanho = 24, extra = 'text-anchor="middle"') =>
  `<text x="${x}" y="${y}" font-size="${tamanho}" ${extra}>${t}</text>`;
/** Texto sobre o desenho, com um halo branco para continuar legível. */
const rotulo = (x, y, t, tamanho = 24, ancora = "middle") =>
  texto(
    x,
    y,
    t,
    tamanho,
    `text-anchor="${ancora}" font-weight="700" stroke="#fff" stroke-width="6" paint-order="stroke"`,
  );

// Escala: um quadrado de 60 = 1,5 m.
const SALAS = [
  rect(40, 620, 160, 90), // escada
  circ(360, 665, 175), // salão
  rect(515, 640, 140, 60),
  rect(640, 565, 300, 210), // capela
  rect(930, 640, 140, 60),
  rect(1060, 150, 260, 660), // ossuário
  rect(950, 210, 120, 70),
  rect(480, 90, 480, 340), // câmara do cavaleiro
];
const SECRETAS = [
  rect(1310, 600, 80, 60), // atrás da parede falsa
  rect(1375, 420, 195, 280), // câmara alagada
  rect(1440, 30, 55, 400), // escada submersa
  rect(690, 30, 800, 45),
  rect(690, 55, 55, 45),
];

/** A união das salas: primeiro todas engrossadas em preto, depois todas em branco por cima. */
function chao(salas, id) {
  const com = (extra) => salas.map((s) => s.replace("/>", `${extra}/>`)).join("");
  return `${com('fill="#000" stroke="#000" stroke-width="16"')}
${com('fill="#fff"')}
<clipPath id="${id}">${salas.join("")}</clipPath>
${rect(0, 0, 1600, 900, `fill="url(#grade)" clip-path="url(#${id})"`)}`;
}

const coluna = (x, y) => circ(x, y, 24, 'fill="#999" stroke="#000" stroke-width="4"');
const estatua = (x, y) =>
  `${rect(x - 20, y - 20, 40, 40, 'fill="#fff" stroke="#000" stroke-width="3"')}${circ(x, y, 10, 'fill="#000"')}`;
const porta = (x, y, a) => rect(x - 7, y, 14, a, 'fill="#fff" stroke="#000" stroke-width="3"');
const grade = (x, y, a) =>
  Array.from({ length: Math.floor(a / 14) + 1 }, (_, i) => circ(x, y + i * 14, 4, 'fill="#000"')).join("");

function comum() {
  const degraus = Array.from({ length: 8 }, (_, i) => linha(55 + i * 17, 624, 55 + i * 17, 706)).join("");
  const cranios = Array.from({ length: 15 }, (_, i) => 180 + i * 42)
    .filter((y) => !(y > 195 && y < 300) && !(y > 400 && y < 560) && !(y > 590 && y < 720))
    .flatMap((y) => [1076, 1304].map((x) => circ(x, y, 9, 'fill="#fff" stroke="#000" stroke-width="2.5"')))
    .join("");
  const lajes = [450, 480, 510].map((y) => linha(1150, y, 1230, y, 'stroke="#000" stroke-width="2"'));
  return `
${degraus}
${rotulo(115, 745, "Porta da cripta", 22)}
${[
  [300, 605],
  [420, 605],
  [300, 725],
  [420, 725],
]
  .map(([x, y]) => coluna(x, y))
  .join("")}
<path d="M360 640 q22 24 8 40 q-4 -12 -10 -16 q2 16 -12 20 q-16 -18 14 -44z" fill="#000"/>
${rotulo(360, 566, "1 · Salão de entrada", 22)}
${[
  [690, 600],
  [890, 600],
  [690, 740],
  [890, 740],
]
  .map(([x, y]) => estatua(x, y))
  .join("")}
${circ(790, 597, 18, 'fill="#fff" stroke="#000" stroke-width="3"')}${circ(790, 597, 9, 'fill="#999"')}
${porta(942, 640, 60)}
${rotulo(790, 680, "2 · Capela", 26)}
${cranios}
${rect(1060, 420, 260, 120, 'fill="url(#fosso)" stroke="#000" stroke-width="4"')}
${rect(1150, 420, 80, 120, 'fill="#fff" stroke="#000" stroke-width="3"')}
${lajes.join("")}${linha(1190, 420, 1190, 540, 'stroke="#000" stroke-width="2"')}
${grade(1063, 212, 66)}
${circ(1095, 195, 7, 'fill="#000"')}${linha(1095, 195, 1118, 178, 'stroke="#000" stroke-width="5"')}
${rotulo(1190, 365, "3 · Ossuário", 26)}
${rotulo(1130, 183, "alavanca", 19, "start")}
${[
  [620, 180],
  [620, 340],
  [820, 180],
  [820, 340],
]
  .map(([x, y]) => coluna(x, y))
  .join("")}
${rect(505, 200, 60, 130, 'fill="#ddd" stroke="#000" stroke-width="4"')}
${linha(535, 215, 535, 315)}${linha(515, 240, 555, 240)}
${rect(575, 205, 14, 120, 'fill="#999" stroke="#000" stroke-width="3"')}
${circ(720, 260, 34, 'fill="none" stroke="#000" stroke-width="3" stroke-dasharray="7 6"')}
${[0, 60, 120]
  .map((g) => linha(686, 260, 754, 260, `stroke="#000" stroke-width="2" stroke-dasharray="7 6" transform="rotate(${g} 720 260)"`))
  .join("")}
${rotulo(720, 135, "4 · Câmara do cavaleiro", 26)}
${texto(60, 70, "Mapa da cripta", 44, 'font-family="Cinzel, serif" font-weight="700"')}
${texto(60, 106, "Sob o Morro da Vigília", 26, "")}
${rect(60, 140, 60, 14, 'fill="#000"')}${rect(120, 140, 60, 14, 'fill="#fff" stroke="#000" stroke-width="2"')}
${texto(60, 182, "1 quadrado = 1,5 m", 22, "")}`;
}

/** Marcador redondo de um ponto secreto. */
const marca = (x, y, t) =>
  `${circ(x, y, 17, 'fill="#000" stroke="#fff" stroke-width="3"')}${texto(x, y + 7, t, t.length > 1 ? 17 : 20, 'text-anchor="middle" fill="#fff" font-weight="700"')}`;

function segredos() {
  const ondas = [450, 500, 550, 600, 650]
    .map(
      (y) =>
        `<path d="M1390 ${y} q20 -12 40 0 t40 0 t40 0 t40 0" fill="none" stroke="#666" stroke-width="2"/>`,
    )
    .join("");
  const degraus = [
    ...Array.from({ length: 12 }, (_, i) => linha(1442, 90 + i * 27, 1493, 90 + i * 27)),
    ...Array.from({ length: 24 }, (_, i) => linha(770 + i * 28, 32, 770 + i * 28, 73)),
  ].join("");
  // O aviso vai no próprio desenho: a página deste mapa não tem folga para mais uma linha.
  return `
${rect(40, 225, 425, 80, 'fill="#000" stroke="#fff" stroke-width="4"')}
${texto(252, 279, "SÓ PARA O MESTRE", 38, 'text-anchor="middle" fill="#fff" font-weight="700"')}
${degraus}
${rotulo(1100, 118, "escada submersa (extra)", 20)}
${ondas}
${[
  [1420, 640],
  [1465, 590],
  [1425, 545],
  [1480, 500],
]
  .map(([x, y]) => rect(x, y, 34, 30, 'fill="#bbb" stroke="#000" stroke-width="3"'))
  .join("")}
${rect(1500, 440, 55, 38, 'fill="#fff" stroke="#000" stroke-width="4"')}${linha(1500, 454, 1555, 454)}
${marca(1527, 505, "E1")}${marca(1500, 560, "E2")}
${rotulo(1472, 735, "E · Câmara alagada", 22)}
${rotulo(1472, 762, "(extra opcional)", 20)}
${linha(1320, 598, 1320, 662, 'stroke="#000" stroke-width="7" stroke-dasharray="9 7"')}
${marca(1348, 630, "S")}
${grade(1063, 644, 52)}
${marca(1030, 620, "G")}
${marca(1090, 780, "T")}
${marca(1110, 575, "M")}
${marca(1280, 480, "R")}
${marca(1190, 480, "!")}
${marca(1105, 480, "4×")}
${marca(1118, 205, "A")}
${marca(315, 665, "g")}${marca(408, 665, "g")}${marca(330, 785, "p")}${marca(395, 785, "t")}
${marca(225, 665, "B")}
${marca(455, 775, "f")}
${marca(935, 600, "1")}${marca(735, 740, "2")}${marca(735, 600, "3")}${marca(845, 740, "4")}
${marca(820, 615, "H")}
${marca(625, 262, "W")}
${marca(720, 260, "L")}
${linha(600, 400, 960, 400, 'stroke="#000" stroke-width="2" stroke-dasharray="4 5"')}
${linha(600, 388, 600, 412)}${linha(960, 388, 960, 412)}
${rotulo(780, 395, "9 m da porta", 20)}`;
}

// Legenda só do mestre, em três colunas.
const LEGENDA = [
  [
    "Entrada e salão",
    "B  Bento espera na porta, com a lanterna.",
    "g  goblins guerreiros (2)   p  lacaio   t  Triz",
    "f  comida roubada. Colunas: +2 de CA.",
    "Passagem atrás da fogueira leva à capela.",
    "Capela",
    "1 a 4  ordem das velas: ajoelhado, rio,",
    "deitado, com as velas. H  pia com água benta.",
    "A porta do fundo abre com o enigma.",
  ],
  [
    "Ossuário",
    "!  lajes viram: Destreza CD 12, 3 m, 1d6.",
    "G  grade da entrada desce com a armadilha.",
    "A  alavanca: abre as duas grades.",
    "T  Tobias (perna quebrada) num nicho.",
    "M  mochila: 4 poções, bilhete e mapa velho.",
    "R  corpo de Rufo, com o medalhão.",
    "4×  esqueletos opcionais, no fundo do fosso.",
    "S  parede falsa (só no extra).",
  ],
  [
    "Câmara alagada (extra)",
    "Água até os joelhos. Baú: 420 PO e água benta.",
    "E1, E2  esqueletos guardiões (um tem a chave).",
    "A escada submersa sobe à câmara final.",
    "Câmara do cavaleiro",
    "W  Sir Aldemar (wight). L  lustre: Atletismo",
    "CD 12 ou ataque à corrente (CA 10).",
    "Sarcófago aberto ao fundo: medalhão aqui.",
    "4 colunas: meia cobertura (+2).",
  ],
];
const TITULOS = new Set(["Entrada e salão", "Capela", "Ossuário", "Câmara alagada (extra)", "Câmara do cavaleiro"]);

function legenda() {
  const colunas = LEGENDA.map((linhas, c) =>
    linhas
      .map((t, i) =>
        texto(
          40 + c * 525,
          920 + i * 26,
          t,
          TITULOS.has(t) ? 22 : 20,
          `xml:space="preserve" ${TITULOS.has(t) ? 'font-weight="700"' : ""}`,
        ),
      )
      .join(""),
  ).join("");
  return `${linha(20, 885, 1580, 885, 'stroke="#000" stroke-width="3"')}${colunas}`;
}

function svg(mestre) {
  const altura = mestre ? 1145 : 900;
  const salas = mestre ? [...SALAS, ...SECRETAS] : SALAS;
  return `<!-- Gerado por frontend/scripts/gen-mapa.mjs (desenho original). Não edite. -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 ${altura}" font-family="'Atkinson Hyperlegible', sans-serif" fill="#000">
<defs>
<pattern id="grade" width="60" height="60" patternUnits="userSpaceOnUse"><path d="M60 0H0V60" fill="none" stroke="#bbb" stroke-width="1.5"/></pattern>
<pattern id="fosso" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="14" height="14" fill="#555"/><line x1="0" y1="0" x2="0" y2="14" stroke="#000" stroke-width="6"/></pattern>
<pattern id="rocha" width="22" height="22" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)"><line x1="0" y1="0" x2="0" y2="9" stroke="#aaa" stroke-width="2"/></pattern>
</defs>
${rect(0, 0, 1600, altura, 'fill="#fff"')}
${rect(0, 0, 1600, mestre ? 885 : 900, 'fill="url(#rocha)"')}
${rect(40, 25, 425, 175, 'fill="#fff" stroke="#000" stroke-width="3"')}
${chao(salas, mestre ? "chao-mestre" : "chao-jogadores")}
${comum()}
${mestre ? `${segredos()}${legenda()}` : ""}
</svg>
`;
}

const arquivos = {
  "cripta-mestre.svg": svg(true),
  "cripta-jogadores.svg": svg(false),
};

if (process.argv.includes("--check")) {
  for (const [nome, desenho] of Object.entries(arquivos)) {
    const caminho = new URL(nome, PASTA);
    if (!existsSync(caminho) || readFileSync(caminho, "utf8") !== desenho) {
      console.error("Mapa desatualizado. Rode: cd frontend && pnpm gen:mapa");
      process.exit(1);
    }
  }
  console.log("Mapa em dia.");
} else {
  mkdirSync(PASTA, { recursive: true });
  for (const [nome, desenho] of Object.entries(arquivos)) writeFileSync(new URL(nome, PASTA), desenho);

  // A imagem que o telão usa (o servidor não lê SVG), em 1920×1080.
  const { chromium } = await import("@playwright/test");
  const fontes = [
    ["Atkinson Hyperlegible", "atkinson-hyperlegible", 400],
    ["Atkinson Hyperlegible", "atkinson-hyperlegible", 700],
    ["Cinzel", "cinzel", 700],
  ]
    .map(([familia, pacote, peso]) => {
      const arquivo = new URL(
        `../node_modules/@fontsource/${pacote}/files/${pacote}-latin-${peso}-normal.woff2`,
        import.meta.url,
      );
      const dados = readFileSync(arquivo).toString("base64");
      return `@font-face{font-family:'${familia}';font-weight:${peso};src:url(data:font/woff2;base64,${dados})}`;
    })
    .join("");
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1.2 });
  await pagina.setContent(
    `<style>${fontes}html,body{margin:0}svg{display:block;width:1600px;height:900px}</style>${arquivos["cripta-jogadores.svg"]}`,
  );
  await pagina.evaluate(() => document.fonts.ready);
  await pagina.screenshot({ path: new URL("cripta-jogadores.png", PASTA).pathname });
  await navegador.close();
  console.log(`Gravado: ${PASTA.pathname}`);
}
