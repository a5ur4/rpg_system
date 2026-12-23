import { describe, expect, it } from "vitest";
import { urlApi, urlWebSocket } from "@/lib/enderecos";

describe("endereços da API", () => {
  it("usa o host da página, sem localhost fixo", () => {
    const pagina = { protocol: "http:", hostname: "192.168.0.106" };
    expect(urlApi(pagina, "/api/health")).toBe("http://192.168.0.106:8000/api/health");
    expect(urlWebSocket(pagina, "/ws")).toBe("ws://192.168.0.106:8000/ws");
  });

  it("usa wss quando a página é https", () => {
    const pagina = { protocol: "https:", hostname: "mesa.local" };
    expect(urlWebSocket(pagina, "/ws")).toBe("wss://mesa.local:8000/ws");
  });
});
