"use client";

import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Botao, cx } from "@/components/ui";

/** Largura da folha (190 mm) em pixels de CSS. */
const LARGURA_DA_FOLHA = 718;

/**
 * Uma página A4 inteira. A letra diminui, a partir de `maximo`, até o conteúdo caber: assim
 * nada é cortado nem passa para uma página quase vazia.
 */
export function Folha({
  children,
  className,
  maximo = 10.5,
  minimo = 6.5,
}: {
  children: ReactNode;
  className?: string;
  maximo?: number;
  minimo?: number;
}) {
  const folha = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = folha.current!;
    const sobra = () => el.scrollHeight > el.clientHeight + 1;
    const ajustar = () => {
      el.classList.remove("transborda");
      // Folga: a impressora quebra as linhas um pouco diferente da tela.
      el.style.paddingBottom = "4mm";
      let pt = maximo;
      el.style.fontSize = `${pt}pt`;
      while (pt > minimo && sobra()) {
        pt -= 0.25;
        el.style.fontSize = `${pt}pt`;
      }
      el.classList.toggle("transborda", sobra());
      el.style.paddingBottom = "";
    };
    ajustar();
    // As fontes podem chegar depois do primeiro desenho.
    void document.fonts?.ready.then(ajustar);
  });
  return (
    <section className="moldura">
      <div ref={folha} className={cx("folha", className)}>
        {children}
      </div>
    </section>
  );
}

/** Prévia em tela cheia, por cima do app; ao imprimir, só ela sai no papel. */
export function Sobreposicao({ aoFechar, children }: { aoFechar: () => void; children: ReactNode }) {
  const [escala, setEscala] = useState(1);
  useEffect(() => {
    const medir = () => setEscala(Math.min(1, (window.innerWidth - 32) / LARGURA_DA_FOLHA));
    medir();
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && aoFechar();
    window.addEventListener("resize", medir);
    document.addEventListener("keydown", tecla);
    return () => {
      window.removeEventListener("resize", medir);
      document.removeEventListener("keydown", tecla);
    };
  }, [aoFechar]);
  return createPortal(
    <div
      className="sobreposicao"
      role="dialog"
      aria-modal="true"
      aria-label="Impressão"
      style={{ "--escala": escala } as React.CSSProperties}
    >
      <div className="barra-de-impressao">
        <Botao variante="primario" onClick={() => window.print()}>
          🖨 Imprimir ou salvar em PDF
        </Botao>
        <Botao onClick={aoFechar}>Fechar</Botao>
      </div>
      <div className="impresso">{children}</div>
    </div>,
    document.body,
  );
}
