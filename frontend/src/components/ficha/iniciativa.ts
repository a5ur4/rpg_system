import type { Enviar } from "@/lib/tempo-real/useSessao";
import type { PedidoRolagem } from "./Rolagem";

export function pedidoDeIniciativa(
  combatenteId: string,
  bonus: number,
  enviar: Enviar,
): PedidoRolagem {
  return {
    titulo: "Iniciativa",
    faces: 20,
    quantidade: 1,
    modificador: bonus,
    teste: { tipo: "iniciativa" },
    enviar: async (resultados, total, modo) => {
      await enviar("combate.iniciativa", { combatenteId, valor: total, modo });
      return resultados ? `Iniciativa ${total} registrada.` : "Iniciativa rolada.";
    },
  };
}
