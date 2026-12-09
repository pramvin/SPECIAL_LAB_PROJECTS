import type { Metadata } from "next";
import { Archivo, Recursive, Source_Code_Pro } from "next/font/google";
import "./globals.css";

const archivo = Archivo({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-archivo",
  display: "swap",
});

const recursive = Recursive({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-recursive",
  display: "swap",
});

const sourceCode = Source_Code_Pro({
  subsets: ["latin"],
  weight: ["500"],
  variable: "--font-source-code",
  display: "swap",
});

export const metadata: Metadata = {
  title: "PlanWise AI — Financial Planning Prototype",
  description:
    "An intelligent personalized agent for individual financial planning. Prototype using example data only.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${archivo.variable} ${recursive.variable} ${sourceCode.variable} h-full`}
    >
      <head>
        {/* Icon font: Material Symbols is not supported by next/font. */}
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link
          href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-full bg-surface font-body text-on-surface antialiased">
        {children}
      </body>
    </html>
  );
}
