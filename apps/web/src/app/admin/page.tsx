"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  CalendarClock,
  Cpu,
  Loader2,
  Lock,
  Rss,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { SourcesTab } from "@/components/admin/SourcesTab";
import { SchedulerTab } from "@/components/admin/SchedulerTab";
import { LLMGatewayTab } from "@/components/admin/LLMGatewayTab";
import { UsersTab } from "@/components/admin/UsersTab";

type AdminTabId = "sources" | "scheduler" | "llm" | "users";

export default function AdminConsolePage() {
  const { authenticated, user, loading } = useAuth();
  const [activeTab, setActiveTab] = useState<AdminTabId>("sources");

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="flex items-center gap-2 text-sm text-[#525B65]">
          <Loader2 className="h-4 w-4 animate-spin text-[#0F2942]" />
          正在驗證管理員權限...
        </div>
      </div>
    );
  }

  if (!authenticated || user?.role !== "admin") {
    return (
      <div className="mx-auto max-w-2xl px-4 py-14 sm:px-6">
        <div className="rounded-lg border border-[#E6E3DA] bg-white p-8 text-center shadow-[0_1px_3px_rgba(15,41,66,0.04)]">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]">
            <Lock className="h-6 w-6" />
          </div>
          <h1 className="mt-4 font-editorial text-xl font-bold text-[#0F2942]">
            僅限管理員存取（RBAC 權限保護）
          </h1>
          <p className="mx-auto mt-2 max-w-md text-xs leading-relaxed text-[#525B65]">
            管理控制台用於管理香港新聞抓取源、每日自動出卷排程、外部模型 API 網關與用戶配額，所有端點均強制驗證{" "}
            <code className="font-mono font-semibold text-[#0F2942]">
              role == &quot;admin&quot;
            </code>
            。
          </p>

          {process.env.NODE_ENV === "development" && (
            <div className="mx-auto mt-4 max-w-md rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3.5 text-left text-xs text-[#525B65]">
              <div className="font-semibold text-[#0F2942]">
                本地自建部署提示（.env.example 預設帳號）
              </div>
              <p className="mt-1 font-mono text-[11px] leading-relaxed">
                Email: admin@openexam.local
                <br />
                Password: ChangeMe123!
              </p>
            </div>
          )}

          <div className="mt-6 flex items-center justify-center gap-3">
            <Link
              href="/login"
              className="rounded-md bg-[#0F2942] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#163B5E]"
            >
              前往管理員登入
            </Link>
            <Link
              href="/"
              className="rounded-md border border-[#D5D0C3] bg-white px-4 py-2.5 text-xs font-medium text-[#525B65] hover:bg-[#FAF9F5]"
            >
              返回每日試卷庫
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const tabs: { id: AdminTabId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "sources", label: "香港媒體與政策源", icon: Rss },
    { id: "scheduler", label: "每日自動出卷排程與任務", icon: CalendarClock },
    { id: "llm", label: "外部模型 API 網關與路由", icon: Cpu },
    { id: "users", label: "用戶與配額管理", icon: Users },
  ];

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="rounded-lg border border-[#E6E3DA] bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-sm border border-[#A7F3D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-semibold text-[#166534]">
              <ShieldCheck className="h-3.5 w-3.5" />
              RBAC ADMIN CONSOLE · {user.email}
            </div>
            <h1 className="mt-2 font-editorial text-2xl font-bold text-[#0F2942]">
              OpenExam 系統管理控制台
            </h1>
            <p className="mt-1 text-xs text-[#525B65]">
              統一管理香港新聞來源、每日自動出卷排程、多模型 API 路由與會員配額
            </p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-1.5 border-t border-[#F0EDE5] pt-4">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-md border px-3.5 py-2 text-xs font-semibold transition ${
                  active
                    ? "border-[#0F2942] bg-[#0F2942] text-white"
                    : "border-[#E6E3DA] bg-[#FAF9F5] text-[#525B65] hover:border-[#0F2942]/40 hover:text-[#0F2942]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="mt-6">
        {activeTab === "sources" && <SourcesTab />}
        {activeTab === "scheduler" && <SchedulerTab />}
        {activeTab === "llm" && <LLMGatewayTab />}
        {activeTab === "users" && <UsersTab />}
      </div>
    </div>
  );
}
