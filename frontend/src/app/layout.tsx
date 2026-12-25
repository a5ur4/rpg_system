import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
// Fontes empacotadas no app: a mesa pode estar sem internet.
import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "@fontsource/cinzel/700.css";
import "./globals.css";
import "@/components/impressao/impressao.css";

export const metadata: Metadata = {
  title: "A Cripta do Último Juramento",
  description: "One-shot de RPG medieval para iniciantes.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#14100d",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className="min-h-dvh antialiased">{children}</body>
    </html>
  );
}
