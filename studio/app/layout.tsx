import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/layout/Sidebar";
import { Header } from "@/components/layout/Header";
import { Toaster } from "@/components/ui/sonner";
import { StoreHydrator } from "@/components/shared/StoreHydrator";

const inter = Inter({
  variable: "--font-sans",
  subsets: ["latin"],
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "Narrato — Studio",
  description: "Your voice. Your story. On every device.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable} dark`}
      style={{ height: "100%", background: "#0A0A0B" }}
    >
      <body
        style={{
          display: "flex",
          height: "100vh",
          overflow: "hidden",
          background: "var(--n-bg)",
          color: "var(--n-tp)",
          margin: 0,
        }}
      >
        <StoreHydrator />
        <Sidebar />
        <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", height: "100vh" }}>
          <Header />
          <main style={{ flex: 1, overflow: "auto" }}>{children}</main>
        </div>
        <Toaster />
      </body>
    </html>
  );
}
