"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, UserPlus } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function RegisterPage() {
  const router = useRouter();
  const { refreshAuth } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError("密碼長度須至少 8 個字元。");
      return;
    }
    setSubmitting(true);
    try {
      await api.register({
        display_name: displayName.trim(),
        email: email.trim(),
        password,
      });
      await refreshAuth();
      router.push("/dashboard");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "註冊失敗，請檢查輸入資料或該電郵是否已註冊。"
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md px-4 py-14 sm:px-6">
      <div className="rounded-lg border border-[#E6E3DA] bg-white p-7 shadow-[0_2px_8px_rgba(15,41,66,0.05)]">
        <div className="mb-5 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md bg-[#0F2942] text-white">
            <UserPlus className="h-5 w-5" />
          </div>
          <h1 className="mt-3 font-editorial text-xl font-bold text-[#0F2942]">
            建立 OpenExam 考生帳號
          </h1>
          <p className="mt-1 text-xs text-[#525B65]">
            開通雲端草稿保存、六維弱項追蹤及每日伺服器批改額度
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="reg-name"
              className="mb-1 block text-xs font-semibold text-[#0F2942]"
            >
              顯示名稱 (Display Name)
            </label>
            <input
              id="reg-name"
              type="text"
              required
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="陳大文 / Alex Chan"
              className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="reg-email"
              className="mb-1 block text-xs font-semibold text-[#0F2942]"
            >
              電郵地址 (Email)
            </label>
            <input
              id="reg-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="candidate@example.com"
              className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="reg-password"
              className="mb-1 block text-xs font-semibold text-[#0F2942]"
            >
              密碼（至少 8 字元）
            </label>
            <input
              id="reg-password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-md border border-[#D5D0C3] px-3 py-2 text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
            />
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs text-[#B91C1C]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-md bg-[#0F2942] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#163B5E] disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {submitting ? "正在建立帳號..." : "完成註冊"}
          </button>
        </form>

        <div className="mt-5 border-t border-[#F0EDE5] pt-4 text-center text-xs text-[#525B65]">
          已有帳號？{" "}
          <Link
            href="/login"
            className="font-semibold text-[#0F2942] hover:underline"
          >
            前往登入
          </Link>
        </div>
      </div>
    </div>
  );
}
