"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BookOpenCheck,
  KeyRound,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Radar,
  ShieldCheck,
  User,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const {
    authenticated,
    user,
    quota,
    isByokActive,
    byokConfig,
    setByokModalOpen,
    logout,
  } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isAdmin = user?.role === "admin";

  const navLinks = [
    { href: "/", label: "每日試卷", icon: BookOpenCheck },
    { href: "/radar", label: "政策雷達", icon: Radar },
    { href: "/dashboard", label: "備試面板", icon: LayoutDashboard },
    {
      href: "/admin",
      label: "管理控制台",
      icon: isAdmin ? ShieldCheck : Lock,
      isRestricted: !isAdmin,
    },
  ];

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/" || pathname.startsWith("/papers/");
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const handleLogout = async () => {
    await logout();
    router.refresh();
  };

  return (
    <header className="sticky top-0 z-40 border-b border-[#E6E3DA] bg-[#FAF9F5]/95 backdrop-blur-sm">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        {/* Brand */}
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="flex h-8 w-8 items-center justify-center rounded border border-[#0F2942] bg-[#0F2942] font-editorial text-sm font-bold text-[#FAF9F5] transition group-hover:bg-[#163B5E]">
              OE
            </div>
            <div className="flex items-baseline gap-2">
              <span className="font-editorial text-base font-bold tracking-tight text-[#0F2942]">
                OpenExam
              </span>
              <span className="rounded-sm border border-[#D5D0C3] bg-white px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[#525B65]">
                HK · JRE
              </span>
            </div>
          </Link>

          {/* Desktop Navigation */}
          <nav className="hidden items-center gap-1 md:flex" aria-label="主導覽列">
            {navLinks.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "bg-[#0F2942] text-white"
                      : "text-[#525B65] hover:bg-[#EDEAE1]/80 hover:text-[#0F2942]"
                  }`}
                >
                  <Icon
                    className={`h-3.5 w-3.5 ${
                      item.isRestricted && !active ? "opacity-60" : ""
                    }`}
                  />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Right Actions: BYOK Pill + Auth */}
        <div className="hidden items-center gap-2.5 md:flex">
          <button
            type="button"
            onClick={() => setByokModalOpen(true)}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
              isByokActive
                ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534] hover:bg-[#D1FAE5]"
                : "border-[#D5D0C3] bg-white text-[#525B65] hover:border-[#0F2942] hover:text-[#0F2942]"
            }`}
            title="設定瀏覽器臨時 BYOK 金鑰"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                isByokActive ? "bg-[#0D9488]" : "bg-[#D5D0C3]"
              }`}
            />
            <KeyRound className="h-3 w-3" />
            <span>
              {isByokActive
                ? `BYOK · ${byokConfig?.provider}`
                : "BYOK 金鑰"}
            </span>
          </button>

          {authenticated && user ? (
            <div className="flex items-center gap-2 border-l border-[#E6E3DA] pl-2.5">
              <div className="text-right leading-tight">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-[#0F2942]">
                  <span>{user.display_name}</span>
                  {isAdmin && (
                    <span className="rounded-sm bg-[#EAF0F6] px-1 py-0.5 text-[10px] font-semibold text-[#0F2942]">
                      ADMIN
                    </span>
                  )}
                </div>
                {quota && !isAdmin && (
                  <div className="text-[10px] text-[#78808A] tabular-nums">
                    批改 {quota.grade_used}/{quota.grade_limit} · 出卷{" "}
                    {quota.gen_used}/{quota.gen_limit}
                  </div>
                )}
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1 rounded-md border border-[#E6E3DA] bg-white px-2.5 py-1 text-xs text-[#525B65] hover:border-[#FECACA] hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                title="登出"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>登出</span>
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2 border-l border-[#E6E3DA] pl-2.5">
              <span className="inline-flex items-center gap-1 rounded-sm bg-[#F3F1EA] px-2 py-0.5 text-[11px] text-[#525B65]">
                <User className="h-3 w-3" />
                訪客模式
              </span>
              <Link
                href="/login"
                className="rounded-md border border-[#D5D0C3] bg-white px-2.5 py-1 text-xs font-medium text-[#0F2942] hover:bg-[#F3F1EA]"
              >
                登入
              </Link>
              <Link
                href="/register"
                className="rounded-md bg-[#0F2942] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#163B5E]"
              >
                註冊
              </Link>
            </div>
          )}
        </div>

        {/* Mobile menu toggle */}
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          className="inline-flex items-center justify-center rounded-md border border-[#D5D0C3] bg-white p-1.5 text-[#0F2942] md:hidden"
          aria-label="切換選單"
        >
          {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t border-[#E6E3DA] bg-white px-4 py-3 md:hidden">
          <div className="flex flex-col gap-1">
            {navLinks.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium ${
                    active
                      ? "bg-[#0F2942] text-white"
                      : "text-[#1C232B] hover:bg-[#FAF9F5]"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#E6E3DA] pt-3">
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                setByokModalOpen(true);
              }}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                isByokActive
                  ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534]"
                  : "border-[#D5D0C3] bg-[#FAF9F5] text-[#525B65]"
              }`}
            >
              <KeyRound className="h-3.5 w-3.5" />
              {isByokActive ? `BYOK · ${byokConfig?.provider}` : "設定 BYOK 金鑰"}
            </button>

            {authenticated && user ? (
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  void handleLogout();
                }}
                className="inline-flex items-center gap-1 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-1 text-xs font-medium text-[#B91C1C]"
              >
                <LogOut className="h-3.5 w-3.5" />
                登出 ({user.display_name})
              </button>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  href="/login"
                  onClick={() => setMobileOpen(false)}
                  className="rounded-md border border-[#D5D0C3] px-3 py-1 text-xs font-medium text-[#0F2942]"
                >
                  登入
                </Link>
                <Link
                  href="/register"
                  onClick={() => setMobileOpen(false)}
                  className="rounded-md bg-[#0F2942] px-3 py-1 text-xs font-medium text-white"
                >
                  註冊
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
