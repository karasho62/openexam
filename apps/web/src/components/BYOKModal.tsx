"use client";

import React, { useEffect, useState } from "react";
import { KeyRound, ShieldAlert, Trash2, X } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import type { ProviderType } from "@/lib/types";

const PROVIDER_DEFAULTS: Record<
  ProviderType,
  { label: string; defaultModel: string; placeholderUrl: string; needsUrl: boolean; needsKey: boolean }
> = {
  openai: {
    label: "OpenAI",
    defaultModel: "gpt-4o",
    placeholderUrl: "https://api.openai.com/v1",
    needsUrl: false,
    needsKey: true,
  },
  anthropic: {
    label: "Anthropic (Claude)",
    defaultModel: "claude-3-5-sonnet-latest",
    placeholderUrl: "https://api.anthropic.com",
    needsUrl: false,
    needsKey: true,
  },
  gemini: {
    label: "Google Gemini",
    defaultModel: "gemini-2.5-pro",
    placeholderUrl: "",
    needsUrl: false,
    needsKey: true,
  },
  openai_compatible: {
    label: "OpenAI-Compatible (DeepSeek / OpenRouter / vLLM)",
    defaultModel: "deepseek-chat",
    placeholderUrl: "https://api.deepseek.com/v1",
    needsUrl: true,
    needsKey: true,
  },
  mock: {
    label: "Mock Provider (本地離線示範)",
    defaultModel: "mock-jre-v1",
    placeholderUrl: "",
    needsUrl: false,
    needsKey: false,
  },
};

export function BYOKModal() {
  const {
    byokConfig,
    isByokActive,
    byokModalOpen,
    setByokModalOpen,
    setByokConfig,
    clearByokConfig,
  } = useAuth();

  const [provider, setProvider] = useState<ProviderType>("openai");
  const [model, setModel] = useState("gpt-4o");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (byokModalOpen) {
      if (byokConfig) {
        setProvider(byokConfig.provider);
        setModel(byokConfig.model);
        setApiKey(byokConfig.apiKey);
        setBaseUrl(byokConfig.baseUrl || "");
      } else {
        setProvider("openai");
        setModel("gpt-4o");
        setApiKey("");
        setBaseUrl("");
      }
      setError(null);
    }
  }, [byokModalOpen, byokConfig]);

  if (!byokModalOpen) return null;

  const meta = PROVIDER_DEFAULTS[provider];

  const handleProviderChange = (next: ProviderType) => {
    setProvider(next);
    setModel(PROVIDER_DEFAULTS[next].defaultModel);
    if (next !== "openai_compatible") {
      setBaseUrl("");
    }
    setError(null);
  };

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (meta.needsKey && !apiKey.trim()) {
      setError("請輸入 API 金鑰，或選擇 Mock Provider 作離線示範。");
      return;
    }
    if (meta.needsUrl && !baseUrl.trim()) {
      setError("OpenAI-Compatible 提供商必須填寫自訂 Base URL。");
      return;
    }
    setByokConfig({
      enabled: true,
      provider,
      model: model.trim() || meta.defaultModel,
      apiKey: apiKey.trim(),
      baseUrl: baseUrl.trim() || undefined,
    });
    setByokModalOpen(false);
  };

  const handleClear = () => {
    clearByokConfig();
    setApiKey("");
    setBaseUrl("");
    setByokModalOpen(false);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F2942]/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="byok-modal-title"
    >
      <div className="w-full max-w-lg rounded-lg border border-[#E6E3DA] bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-md bg-[#0F2942] text-white">
              <KeyRound className="h-4 w-4" />
            </div>
            <div>
              <h2
                id="byok-modal-title"
                className="font-editorial text-base font-bold text-[#0F2942]"
              >
                自帶模型金鑰（BYOK 臨時憑證）
              </h2>
              <p className="text-xs text-[#525B65]">
                無須登入即可觸發 AI 逐段批改或生成模擬卷，不受伺服器每日配額限制
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setByokModalOpen(false)}
            className="rounded p-1 text-[#525B65] hover:bg-[#EDEAE1] hover:text-[#0F2942]"
            aria-label="關閉視窗"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-4 px-5 py-4">
          <div className="flex items-start gap-2.5 rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-xs leading-relaxed text-[#92400E]">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#B45309]" />
            <div>
              <strong className="font-semibold">零落盤安全承諾：</strong>
              金鑰僅存於此瀏覽器分頁的 <code className="font-mono">sessionStorage</code>（關閉分頁即自動銷毀），每次請求透過{" "}
              <code className="font-mono">X-OpenExam-BYOK-*</code> 標頭透傳，絕不寫入伺服器資料庫或日誌。
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-[#0F2942]">
              模型提供商 (Provider)
            </label>
            <select
              value={provider}
              onChange={(e) => handleProviderChange(e.target.value as ProviderType)}
              className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
            >
              {(Object.keys(PROVIDER_DEFAULTS) as ProviderType[]).map((key) => (
                <option key={key} value={key}>
                  {PROVIDER_DEFAULTS[key].label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-[#0F2942]">
              模型名稱 (Model ID)
            </label>
            <input
              type="text"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder={meta.defaultModel}
              className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
            />
          </div>

          {meta.needsKey && (
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-[#0F2942]">
                API Key
              </label>
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="sk-..."
                autoComplete="off"
                className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
              />
            </div>
          )}

          {(provider === "openai_compatible" || provider === "openai") && (
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-[#0F2942]">
                自訂 Base URL{" "}
                <span className="font-normal text-[#78808A]">
                  {meta.needsUrl ? "（必填）" : "（選填，留空則用官方端點）"}
                </span>
              </label>
              <input
                type="url"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder={meta.placeholderUrl}
                className="w-full rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-sm text-[#1C232B] focus:border-[#0F2942] focus:outline-none"
              />
            </div>
          )}

          {error && (
            <p className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs text-[#B91C1C]">
              {error}
            </p>
          )}

          <div className="flex items-center justify-between border-t border-[#E6E3DA] pt-4">
            {isByokActive ? (
              <button
                type="button"
                onClick={handleClear}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-1.5 text-xs font-medium text-[#B91C1C] hover:bg-[#FEE2E2]"
              >
                <Trash2 className="h-3.5 w-3.5" />
                清除金鑰 (Clear Key)
              </button>
            ) : (
              <span className="text-xs text-[#78808A]">目前未啟用 BYOK</span>
            )}
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setByokModalOpen(false)}
                className="rounded-md border border-[#D5D0C3] bg-white px-3.5 py-1.5 text-xs font-medium text-[#525B65] hover:bg-[#FAF9F5]"
              >
                取消
              </button>
              <button
                type="submit"
                className="rounded-md bg-[#0F2942] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#163B5E]"
              >
                啟用臨時金鑰
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
