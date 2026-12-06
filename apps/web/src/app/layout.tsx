import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "OpenExam · 香港公務員 JRE 每日政策模擬試卷與評核平台",
  description:
    "追蹤香港每日公共政策與媒體熱點，自動編製經數值校驗之雙語 JRE 模擬試卷、三小時雙欄考場與 AI 逐段紅筆批改系統。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-HK">
      <body className="antialiased">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
