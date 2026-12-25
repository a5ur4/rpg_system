"use client";

import {
  Component,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { Aviso, Botao, cx } from "@/components/ui";

/** Largura da folha (190 mm) em pixels de CSS. */
const LARGURA_DA_FOLHA = 718;

/** Menor letra do papel: abaixo disso não se lê à mesa. */
const LETRA_MINIMA = 8.5;

/**
 * Uma página A4 inteira. A letra diminui, a partir de `maximo`, até o conteúdo caber. Se nem
 * com a letra mínima couber, avisa em `aoNaoCaber`; sem quem resolva, a folha cresce para
 * outra página (nada é cortado).
 */
export function Folha({
  children,
  className,
  maximo = 10.5,
  aoNaoCaber,
}: {
  children: ReactNode;
  className?: string;
  maximo?: number;
  aoNaoCaber?: () => void;
}) {
  const folha = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = folha.current!;
    const sobra = () => el.scrollHeight > el.clientHeight + 1;
    let velho = false;
    const ajustar = () => {
      if (velho) return;
      el.classList.remove("transborda");
      // Folga: a impressora quebra as linhas um pouco diferente da tela.
      el.style.paddingBottom = "4mm";
      let pt = maximo;
      el.style.fontSize = `${pt}pt`;
      while (pt > LETRA_MINIMA && sobra()) {
        pt -= 0.25;
        el.style.fontSize = `${pt}pt`;
      }
      const naoCoube = sobra();
      el.classList.toggle("transborda", naoCoube);
      el.style.paddingBottom = "";
      // Só com as fontes certas: com a provisória a medida engana.
      if (naoCoube && document.fonts?.status !== "loading") aoNaoCaber?.();
    };
    ajustar();
    // As fontes podem chegar depois do primeiro desenho.
    void document.fonts?.ready.then(ajustar);
    return () => {
      velho = true;
    };
  });
  return (
    <section className="moldura">
      <div ref={folha} className={cx("folha", className)}>
        {children}
      </div>
    </section>
  );
}

/** Um erro ao montar o papel fica no documento: o app em volta continua de pé. */
export class Protegido extends Component<{ children: ReactNode }, { falhou: boolean }> {
  state = { falhou: false };
  static getDerivedStateFromError() {
    return { falhou: true };
  }
  render() {
    if (!this.state.falhou) return this.props.children;
    return (
      // O `scripts/imprimir.sh` procura esta marca para não salvar um PDF com o erro.
      <div data-testid="erro-de-impressao">
        <Aviso tom="perigo">
          Não deu para montar este material. O resto do app continua funcionando.
        </Aviso>
      </div>
    );
  }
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
      <div className="impresso">
        <Protegido>{children}</Protegido>
      </div>
    </div>,
    document.body,
  );
}
