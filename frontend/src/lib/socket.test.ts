import { describe, expect, it, vi } from "vitest";
import { fecharSocket } from "./socket";

function falso(readyState: number) {
  return {
    readyState,
    close: vi.fn(),
    onopen: null,
    onmessage: () => {},
    onclose: () => {},
  } as unknown as WebSocket;
}

describe("fecharSocket", () => {
  it("espera abrir para fechar, senão o navegador acusa erro", () => {
    const socket = falso(0);
    fecharSocket(socket);
    expect(socket.close).not.toHaveBeenCalled();
    expect([socket.onmessage, socket.onclose]).toEqual([null, null]);
    socket.onopen?.({} as Event);
    expect(socket.close).toHaveBeenCalledOnce();
  });

  it("fecha na hora o que já abriu", () => {
    const socket = falso(1);
    fecharSocket(socket);
    expect(socket.close).toHaveBeenCalledOnce();
  });
});
