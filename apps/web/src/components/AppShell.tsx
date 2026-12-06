"use client";

import React from "react";
import { AuthProvider } from "@/lib/auth-context";
import { Navbar } from "./Navbar";
import { BYOKModal } from "./BYOKModal";

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <div className="flex min-h-screen flex-col bg-[#FAF9F5] text-[#1C232B]">
        <Navbar />
        <main className="flex-1">{children}</main>
        <footer className="border-t border-[#E6E3DA] bg-[#F6F4EE] py-5 text-xs text-[#78808A]">
          <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-2 px-4 sm:flex-row sm:items-center sm:px-6">
            <p>
              <strong className="font-editorial text-[#0F2942]">OpenExam</strong>{" "}
              · 香港公務員聯合招聘考試（JRE）開源政策論述與模擬考場引擎
            </p>
            <p>
              Clean-Room 公共政策練習引擎 · 題內標示為虛構之統計數據僅供考試練習，並非官方統計
            </p>
          </div>
        </footer>
        <BYOKModal />
      </div>
    </AuthProvider>
  );
}
