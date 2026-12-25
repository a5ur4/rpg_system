import { crc32, deflateSync } from "node:zlib";

/** Um PNG de verdade, desenhado na hora: fundo em degradê, moldura e um "rosto" no terço de cima. */
export function png(largura: number, altura: number, cor: [number, number, number]): Buffer {
  const linhas = Buffer.alloc((largura * 3 + 1) * altura);
  const raio = Math.min(largura, altura) * 0.18;
  for (let y = 0; y < altura; y++) {
    const inicio = y * (largura * 3 + 1);
    for (let x = 0; x < largura; x++) {
      const moldura = x < 12 || y < 12 || x >= largura - 12 || y >= altura - 12;
      const rosto = Math.hypot(x - largura / 2, y - altura / 3) < raio;
      const sombra = 1 - (0.6 * y) / altura;
      const tom = moldura ? [217, 164, 65] : rosto ? [235, 225, 200] : cor.map((c) => c * sombra);
      linhas.set(tom.map(Math.round), inicio + 1 + x * 3);
    }
  }
  const bloco = (tipo: string, dados: Buffer) => {
    const corpo = Buffer.concat([Buffer.from(tipo), dados]);
    const tamanho = Buffer.alloc(4);
    tamanho.writeUInt32BE(dados.length);
    const soma = Buffer.alloc(4);
    soma.writeUInt32BE(crc32(corpo));
    return Buffer.concat([tamanho, corpo, soma]);
  };
  const cabecalho = Buffer.alloc(13);
  cabecalho.writeUInt32BE(largura, 0);
  cabecalho.writeUInt32BE(altura, 4);
  cabecalho.set([8, 2, 0, 0, 0], 8);
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    bloco("IHDR", cabecalho),
    bloco("IDAT", deflateSync(linhas)),
    bloco("IEND", Buffer.alloc(0)),
  ]);
}

export const arquivo = (nome: string, largura: number, altura: number, cor: [number, number, number]) => ({
  name: nome,
  mimeType: "image/png",
  buffer: png(largura, altura, cor),
});
