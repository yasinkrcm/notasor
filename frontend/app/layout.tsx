import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NotaSor",
  description: "Yerel RAG soru-cevap: PDF'lerinize sorun, kaynak sayfasıyla cevap alın.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="tr">
      <body>{children}</body>
    </html>
  );
}
