/**
 * Fecha um WebSocket sem deixar erro no console. Fechar antes de abrir faz o navegador
 * acusar falha, e o modo estrito do React desfaz a conexão logo depois de criá-la.
 */
export function fecharSocket(socket: WebSocket): void {
  socket.onmessage = null;
  socket.onclose = null;
  if (socket.readyState === 0 /* CONNECTING */) socket.onopen = () => socket.close();
  else socket.close();
}
