import type { Metadata, Viewport } from "next";
import { Atkinson_Hyperlegible, Noto_Sans_Ethiopic, Noto_Serif_Ethiopic, Young_Serif } from "next/font/google";
import { AppShell } from "@/components/AppShell";
import { LangProvider } from "@/components/LangProvider";
import "./globals.css";

// Atkinson Hyperlegible was designed for readers with low vision: clear letter shapes for tired eyes.
const atkinson = Atkinson_Hyperlegible({ subsets: ["latin"], weight: ["400", "700"], variable: "--font-atkinson" });
const youngSerif = Young_Serif({ subsets: ["latin"], weight: "400", variable: "--font-young-serif" });
const notoEthiopic = Noto_Sans_Ethiopic({ subsets: ["ethiopic"], variable: "--font-noto-ethiopic" });
const notoSerifEthiopic = Noto_Serif_Ethiopic({ subsets: ["ethiopic"], variable: "--font-noto-serif-ethiopic" });

export const metadata: Metadata = {
  title: "MamaSpeace · የእናት ሰላም",
  description: "MamaSpeace (የእናት ሰላም, a mother's peace): safe support for mothers after birth, in Amharic, English and French.",
};

export const viewport: Viewport = {
  themeColor: "#2f7d6b",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="am"
      className={`${atkinson.variable} ${youngSerif.variable} ${notoEthiopic.variable} ${notoSerifEthiopic.variable}`}
    >
      <body>
        <LangProvider>
          <AppShell>{children}</AppShell>
        </LangProvider>
      </body>
    </html>
  );
}
