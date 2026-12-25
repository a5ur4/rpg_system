import { describe, expect, it } from "vitest";
import { porFora, urlApi, urlWebSocket } from "@/lib/enderecos";

describe("endereços da API", () => {
  it("no Wi-Fi usa o host da página, sem localhost fixo, na porta da API", () => {
    const pagina = { protocol: "http:", hostname: "192.168.0.106", host: "192.168.0.106:3000" };
    expect(porFora(pagina)).toBe(false);
    expect(urlApi(pagina, "/api/health")).toBe("http://192.168.0.106:8000/api/health");
    expect(urlWebSocket(pagina, "/ws")).toBe("ws://192.168.0.106:8000/ws");
  });

  it("pelo link externo, tudo sai do mesmo endereço e porta", () => {
    const host = "computador.exemplo.ts.net:8443";
    const pagina = { protocol: "https:", hostname: "computador.exemplo.ts.net", host };
    expect(porFora(pagina)).toBe(true);
    expect(urlApi(pagina, "/api/regras")).toBe(`https://${host}/api/regras`);
    expect(urlWebSocket(pagina, "/ws")).toBe(`wss://${host}/ws`);
  });
});
