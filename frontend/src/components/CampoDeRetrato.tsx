"use client";

import { useState, type ChangeEvent } from "react";
import { Aviso } from "./ui";

/** Escolhe uma foto e manda na hora. O servidor a guarda sem metadados, com cópias reduzidas. */
export function CampoDeRetrato({
  aoEnviar,
}: {
  aoEnviar: (formulario: FormData) => Promise<void>;
}) {
  const [estado, setEstado] = useState<"parado" | "enviando">("parado");
  const [erro, setErro] = useState("");

  async function escolher(evento: ChangeEvent<HTMLInputElement>) {
    const campo = evento.target;
    const arquivo = campo.files?.[0];
    if (!arquivo) return;
    const formulario = new FormData();
    formulario.append("arquivo", arquivo);
    setErro("");
    setEstado("enviando");
    try {
      await aoEnviar(formulario);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não deu para enviar a imagem.");
    }
    setEstado("parado");
    campo.value = "";
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="flex min-h-11 cursor-pointer items-center justify-center rounded-lg border border-borda bg-realce px-4 py-2 focus-within:outline-3 focus-within:outline-ouro">
        {estado === "enviando" ? "Enviando…" : "📷 Escolher retrato (foto ou desenho)"}
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          disabled={estado === "enviando"}
          onChange={escolher}
        />
      </label>
      {erro && <Aviso tom="perigo">{erro}</Aviso>}
    </div>
  );
}
