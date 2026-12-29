import type { Metadata, Viewport } from "next";
import "./globals.css";
import { I18nProvider } from "@/lib/i18n/provider";
import { OfflineIndicator } from "@/components/offline-indicator";
import { ThemeProvider } from "next-themes";

export const metadata: Metadata = {
  title: "Agrodesk",
  description: "Follow up every lead. Help every farmer.",
  manifest: "/manifest.json",
};

export const viewport: Viewport = {
  themeColor: [{ media: "(prefers-color-scheme: light)", color: "#f5f6f0" }, { media: "(prefers-color-scheme: dark)", color: "#0d0d0d" }],
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" dir="ltr" suppressHydrationWarning>
      <body>
        <ThemeProvider attribute="class" storageKey="agrodesk.dealerTheme" defaultTheme="system">
          <I18nProvider>
            <OfflineIndicator />
            {children}
          </I18nProvider>
        </ThemeProvider>
        <script
          dangerouslySetInnerHTML={{
            __html:
              "if('serviceWorker' in navigator){window.addEventListener('load',()=>navigator.serviceWorker.register('/sw.js').catch(()=>{}));}",
          }}
        />
      </body>
    </html>
  );
}
