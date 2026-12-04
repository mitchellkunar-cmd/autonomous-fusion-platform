import type { Metadata } from "next";
import "./globals.css";
import Sidebar from "@/components/Sidebar";
import { FusionConnectionProvider } from "@/lib/fusion-connection";

export const metadata: Metadata = {
  title: "Autonomous Fusion Platform",
  description:
    "AI-powered Oracle Fusion Cloud development, testing, and operations",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <link
          href="https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;500;600;700&family=Source+Sans+Pro:wght@400;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="font-body bg-bg text-text-primary">
        <FusionConnectionProvider>
          <div className="flex h-screen overflow-hidden">
            <Sidebar />
            <main className="flex-1 overflow-y-auto bg-bg">
              <div className="mx-auto max-w-7xl px-6 py-8 lg:px-10">
                {children}
              </div>
            </main>
          </div>
        </FusionConnectionProvider>
      </body>
    </html>
  );
}
