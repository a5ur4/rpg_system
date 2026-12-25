"use client";

import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** O roteiro do mestre, com tabelas, numa tela de notebook. */
export function Texto({ children }: { children: string }) {
  return (
    <div className="guia">
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          h3: (p) => <h3 className="mt-3 text-ouro">{p.children}</h3>,
          p: (p) => <p className="my-2">{p.children}</p>,
          ul: (p) => <ul className="my-2 list-disc pl-5">{p.children}</ul>,
          ol: (p) => <ol className="my-2 list-decimal pl-5">{p.children}</ol>,
          blockquote: (p) => (
            <blockquote className="my-2 border-l-4 border-ouro pl-3 text-lg">{p.children}</blockquote>
          ),
          table: (p) => <table className="my-2 w-full border-collapse text-sm">{p.children}</table>,
          th: (p) => <th className="border border-borda p-1 text-left">{p.children}</th>,
          td: (p) => <td className="border border-borda p-1 align-top">{p.children}</td>,
        }}
      >
        {children}
      </Markdown>
    </div>
  );
}
