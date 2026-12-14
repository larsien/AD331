import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Multimodal Grounding Inspector",
  description: "Image + voice multimodal analysis with real-time visual grounding boxes over SSE.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-zinc-100 font-sans text-zinc-900 antialiased">{children}</body>
    </html>
  );
}
