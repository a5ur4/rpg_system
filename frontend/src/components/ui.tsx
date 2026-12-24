"use client";

import {
  createContext,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type TextareaHTMLAttributes,
} from "react";

export function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

const VARIANTES = {
  primario: "border-ouro bg-ouro text-fundo font-bold",
  secundario: "border-borda bg-realce text-texto",
  perigo: "border-perigo bg-perigo-fundo text-texto font-bold",
  cura: "border-cura bg-cura-fundo text-texto font-bold",
  fantasma: "border-transparent bg-transparent text-ouro underline",
};

/** Verdadeiro enquanto uma mudança na ficha espera a resposta do servidor. */
export const Ocupado = createContext(false);

type BotaoProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: keyof typeof VARIANTES;
  /** Muda a ficha: não aceita toque enquanto houver envio, e o tocado mostra "Enviando…". */
  muda?: boolean;
};

export function Botao({
  variante = "secundario",
  className,
  type,
  muda,
  disabled,
  onClick,
  children,
  ...props
}: BotaoProps) {
  const ocupado = useContext(Ocupado) && !!muda;
  const [tocado, setTocado] = useState(false);
  if (tocado && !ocupado) setTocado(false);
  return (
    <button
      type={type ?? "button"}
      disabled={disabled || ocupado}
      aria-busy={(tocado && ocupado) || undefined}
      onClick={(evento) => {
        if (muda) setTocado(true);
        onClick?.(evento);
      }}
      className={cx(
        "inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-lg border px-4 py-2 text-center",
        "disabled:cursor-not-allowed disabled:border-dashed disabled:opacity-55",
        VARIANTES[variante],
        className,
      )}
      {...props}
    >
      {tocado && ocupado ? "Enviando…" : children}
    </button>
  );
}

export function Cartao({
  titulo,
  acao,
  children,
  className,
}: {
  titulo?: ReactNode;
  acao?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cx("rounded-xl border border-borda bg-superficie p-3", className)}>
      {(titulo || acao) && (
        <div className="mb-2 flex items-center justify-between gap-2">
          {titulo && <h2>{titulo}</h2>}
          {acao}
        </div>
      )}
      {children}
    </section>
  );
}

const TONS = {
  neutro: "border-borda bg-realce",
  ouro: "border-ouro bg-ouro-fundo",
  perigo: "border-perigo bg-perigo-fundo",
  cura: "border-cura bg-cura-fundo",
  arcano: "border-arcano bg-arcano-fundo",
};

/** Sempre com texto (ou ícone e texto): o estado não depende só da cor. */
export function Etiqueta({
  tom = "neutro",
  children,
}: {
  tom?: keyof typeof TONS;
  children: ReactNode;
}) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-sm font-bold",
        TONS[tom],
      )}
    >
      {children}
    </span>
  );
}

export function Aviso({
  tom = "ouro",
  children,
}: {
  tom?: keyof typeof TONS;
  children: ReactNode;
}) {
  return (
    <div role={tom === "perigo" ? "alert" : "status"} className={cx("rounded-lg border p-3", TONS[tom])}>
      {children}
    </div>
  );
}

/** Painel que sobe de baixo, com o resto da tela atrás. */
export function Folha({
  titulo,
  aoFechar,
  children,
}: {
  titulo: ReactNode;
  aoFechar: () => void;
  children: ReactNode;
}) {
  const id = useId();
  const painel = useRef<HTMLDivElement>(null);
  const fechar = useRef(aoFechar);
  useEffect(() => {
    fechar.current = aoFechar;
  }, [aoFechar]);
  useEffect(() => {
    const antes = document.activeElement as HTMLElement | null;
    painel.current?.focus();
    const tecla = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      // Com duas folhas abertas, fecha só a de cima.
      const todas = document.querySelectorAll('[role="dialog"]');
      if (todas[todas.length - 1] === painel.current) fechar.current();
    };
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("keydown", tecla);
      antes?.focus();
    };
  }, []);
  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center">
      <div aria-hidden className="absolute inset-0 bg-black/70" onClick={aoFechar} />
      <div
        ref={painel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={id}
        tabIndex={-1}
        className="relative flex max-h-[92dvh] w-full max-w-xl flex-col rounded-t-2xl border border-ouro bg-superficie"
      >
        <div className="flex items-center justify-between gap-2 border-b border-borda p-3">
          <h2 id={id}>{titulo}</h2>
          <Botao onClick={aoFechar} aria-label="Fechar">
            ✕
          </Botao>
        </div>
        <div className="flex flex-col gap-3 overflow-y-auto p-3 pb-6">{children}</div>
      </div>
    </div>
  );
}

export function Confirmacao({
  titulo,
  children,
  confirmar,
  perigo,
  muda,
  aoConfirmar,
  aoFechar,
}: {
  muda?: boolean;
  titulo: string;
  children: ReactNode;
  confirmar: string;
  perigo?: boolean;
  aoConfirmar: () => void;
  aoFechar: () => void;
}) {
  return (
    <Folha titulo={titulo} aoFechar={aoFechar}>
      <div>{children}</div>
      <div className="grid grid-cols-2 gap-2">
        <Botao onClick={aoFechar}>Cancelar</Botao>
        <Botao
          muda={muda}
          variante={perigo ? "perigo" : "primario"}
          onClick={() => {
            aoFechar();
            aoConfirmar();
          }}
        >
          {confirmar}
        </Botao>
      </div>
    </Folha>
  );
}

export function Campo({
  rotulo,
  dica,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { rotulo: string; dica?: ReactNode }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="font-bold">
        {rotulo}
      </label>
      <input id={id} className="campo" aria-describedby={dica ? `${id}-d` : undefined} {...props} />
      {dica && (
        <p id={`${id}-d`} className="text-sm text-suave">
          {dica}
        </p>
      )}
    </div>
  );
}

export function AreaDeTexto({
  rotulo,
  dica,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { rotulo: string; dica?: ReactNode }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="font-bold">
        {rotulo}
      </label>
      <textarea id={id} className="campo" rows={3} {...props} />
      {dica && <p className="text-sm text-suave">{dica}</p>}
    </div>
  );
}

/** Botões lado a lado onde só um vale (abas, modos). */
export function Segmentos<T extends string>({
  rotulo,
  opcoes,
  valor,
  aoMudar,
}: {
  rotulo: string;
  opcoes: { id: T; nome: string }[];
  valor: T;
  aoMudar: (id: T) => void;
}) {
  return (
    <div role="group" aria-label={rotulo} className="flex flex-wrap gap-1">
      {opcoes.map((o) => (
        <Botao
          key={o.id}
          className="flex-auto px-2"
          variante={o.id === valor ? "primario" : "secundario"}
          aria-pressed={o.id === valor}
          // Tocar no que já está escolhido não desfaz nada.
          onClick={() => o.id !== valor && aoMudar(o.id)}
        >
          {o.nome}
        </Botao>
      ))}
    </div>
  );
}

export function BarraDeVida({ atual, maximo }: { atual: number; maximo: number }) {
  const parte = maximo ? Math.min(1, atual / maximo) : 0;
  const cor = parte > 0.5 ? "bg-cura" : parte > 0 ? "bg-perigo" : "bg-transparent";
  return (
    <div aria-hidden className="h-1.5 w-full overflow-hidden rounded-full bg-fundo">
      <div className={cx("h-full", cor)} style={{ width: `${parte * 100}%` }} />
    </div>
  );
}

export function Retrato({
  url,
  nome,
  tamanho = "h-12 w-12",
}: {
  url: string | null;
  nome: string;
  tamanho?: string;
}) {
  const classe = cx("shrink-0 rounded-full border border-ouro object-cover", tamanho);
  if (url) {
    // As imagens vêm da API local, já reduzidas pelo servidor.
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url} alt={`Retrato de ${nome}`} className={classe} />;
  }
  return (
    <span aria-hidden className={cx(classe, "flex items-center justify-center bg-realce font-titulo")}>
      {nome.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

export function Carregando({ children = "Carregando…" }: { children?: ReactNode }) {
  return (
    <p role="status" className="p-6 text-center text-suave">
      {children}
    </p>
  );
}
