"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Cpu,
  Loader2,
  Pencil,
  Plus,
  Route,
  Save,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { LLM_STAGE_LABELS } from "@/lib/exam-utils";
import type {
  LLMProviderOut,
  LLMProviderTestResponse,
  LLMRoutingOut,
  LLMStage,
  LLMUsageResponse,
  ProviderType,
} from "@/lib/types";

const STAGES: LLMStage[] = [
  "fast_screen",
  "blueprint",
  "paper_draft",
  "answer_key",
  "grader",
];

export function LLMGatewayTab() {
  const [providers, setProviders] = useState<LLMProviderOut[]>([]);
  const [routes, setRoutes] = useState<LLMRoutingOut[]>([]);
  const [usage, setUsage] = useState<LLMUsageResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Add Provider Form
  const [showAdd, setShowAdd] = useState(false);
  const [newName, setNewName] = useState("");
  const [newType, setNewType] = useState<ProviderType>("openai");
  const [newBaseUrl, setNewBaseUrl] = useState("");
  const [newApiKey, setNewApiKey] = useState("");
  const [newModels, setNewModels] = useState("gpt-4o, gpt-4o-mini");
  const [savingProvider, setSavingProvider] = useState(false);

  // Edit Provider Form
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editName, setEditName] = useState("");
  const [editType, setEditType] = useState<ProviderType>("openai");
  const [editBaseUrl, setEditBaseUrl] = useState("");
  const [editApiKey, setEditApiKey] = useState("");
  const [editModels, setEditModels] = useState("");
  const [editEnabled, setEditEnabled] = useState(true);
  const [savingEdit, setSavingEdit] = useState(false);
  const [togglingId, setTogglingId] = useState<number | null>(null);

  // Testing & routing save state
  const [testingId, setTestingId] = useState<number | null>(null);
  const [testResults, setTestResults] = useState<
    Record<number, LLMProviderTestResponse>
  >({});
  const [savingRouting, setSavingRouting] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pRes, rRes, uRes] = await Promise.all([
        api.adminListProviders(),
        api.adminGetRouting(),
        api.adminGetUsage(30),
      ]);
      setProviders(pRes.items);
      const routeMap = new Map(rRes.items.map((r) => [r.stage, r]));
      const fallbackProvider = pRes.items[0];
      setRoutes(
        STAGES.map((stage) => {
          const existing = routeMap.get(stage);
          if (existing) return existing;
          return {
            stage,
            provider_id: fallbackProvider?.id ?? 0,
            model_name: fallbackProvider?.models?.[0] ?? "mock-jre-v1",
            temperature: 0.3,
            max_tokens: 4096,
          };
        })
      );
      setUsage(uRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "載入外部模型網關與用量統計失敗。"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAddProvider = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProvider(true);
    setError(null);
    setNotice(null);
    try {
      const models = newModels
        .split(",")
        .map((m) => m.trim())
        .filter(Boolean);
      await api.adminCreateProvider({
        name: newName.trim(),
        provider_type: newType,
        base_url: newBaseUrl.trim() || null,
        api_key: newApiKey.trim() || null,
        models: models.length > 0 ? models : ["gpt-4o"],
        is_enabled: true,
      });
      setNewName("");
      setNewBaseUrl("");
      setNewApiKey("");
      setShowAdd(false);
      setNotice("已新增外部模型提供商（API 金鑰已於伺服器 Fernet 加密儲存）。");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "新增模型提供商失敗。");
    } finally {
      setSavingProvider(false);
    }
  };

  const startEditProvider = (provider: LLMProviderOut) => {
    if (editingId === provider.id) {
      setEditingId(null);
      return;
    }
    setEditingId(provider.id);
    setEditName(provider.name);
    setEditType(provider.provider_type);
    setEditBaseUrl(provider.base_url ?? "");
    setEditApiKey("");
    setEditModels((provider.models || []).join(", "));
    setEditEnabled(provider.is_enabled);
    setError(null);
    setNotice(null);
  };

  const handleToggleProvider = async (provider: LLMProviderOut) => {
    setTogglingId(provider.id);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.adminUpdateProvider(provider.id, {
        is_enabled: !provider.is_enabled,
      });
      setProviders((prev) =>
        prev.map((item) => (item.id === provider.id ? updated : item))
      );
      if (editingId === provider.id) {
        setEditEnabled(updated.is_enabled);
      }
      setNotice(
        `已${updated.is_enabled ? "啟用" : "停用"}模型提供商「${updated.name}」。`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "切換模型提供商狀態失敗。");
    } finally {
      setTogglingId(null);
    }
  };

  const handleSaveEditProvider = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editingId === null) return;
    setSavingEdit(true);
    setError(null);
    setNotice(null);
    try {
      const models = editModels
        .split(",")
        .map((m) => m.trim())
        .filter(Boolean);
      const payload: {
        name: string;
        provider_type: ProviderType;
        base_url: string;
        api_key?: string;
        models: string[];
        is_enabled: boolean;
      } = {
        name: editName.trim(),
        provider_type: editType,
        base_url: editBaseUrl.trim(),
        models: models.length > 0 ? models : ["gpt-4o"],
        is_enabled: editEnabled,
      };
      if (editApiKey.trim()) {
        payload.api_key = editApiKey.trim();
      }
      await api.adminUpdateProvider(editingId, payload);
      setEditingId(null);
      setEditApiKey("");
      setNotice(
        editApiKey.trim()
          ? "已更新模型提供商配置並完成 API 金鑰輪換。"
          : "已更新模型提供商配置。"
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "更新模型提供商失敗。");
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDeleteProvider = async (id: number) => {
    if (!window.confirm("確定刪除此外部模型提供商？")) return;
    setError(null);
    try {
      await api.adminDeleteProvider(id);
      if (editingId === id) {
        setEditingId(null);
      }
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "刪除模型提供商失敗。");
    }
  };

  const handleTestProvider = async (provider: LLMProviderOut) => {
    setTestingId(provider.id);
    setError(null);
    try {
      const res = await api.adminTestProvider(
        provider.id,
        provider.models[0] || undefined
      );
      setTestResults((prev) => ({ ...prev, [provider.id]: res }));
    } catch (err) {
      setTestResults((prev) => ({
        ...prev,
        [provider.id]: {
          ok: false,
          latency_ms: 0,
          message: err instanceof ApiError ? err.detail : "連接測試失敗",
        },
      }));
    } finally {
      setTestingId(null);
    }
  };

  const handleSaveRouting = async () => {
    setSavingRouting(true);
    setError(null);
    setNotice(null);
    try {
      const validRoutes = routes.filter((r) => r.provider_id > 0);
      await api.adminUpdateRouting(
        validRoutes.map((r) => ({
          stage: r.stage,
          provider_id: r.provider_id,
          model_name: r.model_name.trim(),
          temperature: Number(r.temperature),
          max_tokens: Number(r.max_tokens),
        }))
      );
      setNotice("五階段模型路由配置已儲存。");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "儲存模型路由失敗。");
    } finally {
      setSavingRouting(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="flex items-center gap-2 rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-xs text-[#166534]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* 1. Providers Section */}
      <section className="rounded-lg border border-[#E6E3DA] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-3.5">
          <div>
            <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#0F2942]">
              <Cpu className="h-4 w-4" />
              外部 LLM 提供商網關 ({providers.length})
            </h2>
            <p className="text-xs text-[#525B65]">
              支援 OpenAI、Anthropic、Gemini、DeepSeek／OpenRouter（OpenAI-Compatible）及離線 Mock；金鑰僅回傳遮罩提示
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#163B5E]"
          >
            <Plus className="h-3.5 w-3.5" />
            新增模型提供商
          </button>
        </div>

        {showAdd && (
          <form
            onSubmit={handleAddProvider}
            className="border-b border-[#E6E3DA] bg-[#FAF9F5]/70 p-4 space-y-3"
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <input
                type="text"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="顯示名稱（如：DeepSeek Production）"
                className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs"
              />
              <select
                value={newType}
                onChange={(e) => setNewType(e.target.value as ProviderType)}
                className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs"
              >
                <option value="openai">openai</option>
                <option value="anthropic">anthropic</option>
                <option value="gemini">gemini</option>
                <option value="openai_compatible">openai_compatible</option>
                <option value="mock">mock</option>
              </select>
              <input
                type="password"
                value={newApiKey}
                onChange={(e) => setNewApiKey(e.target.value)}
                placeholder="API Key（加密儲存，mock 可留空）"
                autoComplete="off"
                className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs"
              />
              <input
                type="url"
                value={newBaseUrl}
                onChange={(e) => setNewBaseUrl(e.target.value)}
                placeholder="Base URL（openai_compatible 必填）"
                className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs"
              />
              <input
                type="text"
                required
                value={newModels}
                onChange={(e) => setNewModels(e.target.value)}
                placeholder="可用模型，逗號分隔（如 gpt-4o, gpt-4o-mini）"
                className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs sm:col-span-2"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowAdd(false)}
                className="rounded border border-[#D5D0C3] bg-white px-3 py-1.5 text-xs text-[#525B65]"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={savingProvider}
                className="inline-flex items-center gap-1 rounded bg-[#0F2942] px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                {savingProvider && <Loader2 className="h-3 w-3 animate-spin" />}
                儲存提供商
              </button>
            </div>
          </form>
        )}

        <div className="divide-y divide-[#EDEAE1]">
          {loading && providers.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#78808A]">
              載入中...
            </div>
          ) : (
            providers.map((p) => {
              const testRes = testResults[p.id];
              const isEditing = editingId === p.id;
              return (
                <div key={p.id} className={!p.is_enabled ? "bg-[#FAF9F5]/60" : ""}>
                  <div className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          disabled={togglingId === p.id}
                          onClick={() => void handleToggleProvider(p)}
                          className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition disabled:opacity-50 ${
                            p.is_enabled ? "bg-[#166534]" : "bg-[#D5D0C3]"
                          }`}
                          aria-label={`切換 ${p.name} 啟用狀態`}
                          title={p.is_enabled ? "點擊停用提供商" : "點擊啟用提供商"}
                        >
                          <span
                            className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition ${
                              p.is_enabled ? "translate-x-4.5" : "translate-x-1"
                            }`}
                          />
                        </button>
                        <span
                          className={`font-semibold ${
                            p.is_enabled
                              ? "text-[#0F2942]"
                              : "text-[#78808A] line-through"
                          }`}
                        >
                          {p.name}
                        </span>
                        <span className="rounded-sm border border-[#C5D5E6] bg-[#EAF0F6] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#0F2942]">
                          {p.provider_type}
                        </span>
                        <span
                          className={`rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold ${
                            p.is_enabled
                              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#166534]"
                              : "border-[#D5D0C3] bg-[#F3F1EA] text-[#525B65]"
                          }`}
                        >
                          {p.is_enabled ? "已啟用" : "已停用"}
                        </span>
                        <span className="font-mono text-[11px] text-[#78808A]">
                          金鑰：{p.api_key_masked || (p.has_api_key ? "已加密儲存" : "未設定")}
                        </span>
                      </div>
                      {p.base_url && (
                        <div className="mt-0.5 font-mono text-[11px] text-[#78808A]">
                          {p.base_url}
                        </div>
                      )}
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {(p.models || []).map((m) => (
                          <span
                            key={`${p.id}-${m}`}
                            className="rounded-sm border border-[#E6E3DA] bg-[#FAF9F5] px-2 py-0.5 font-mono text-[11px] text-[#1C232B]"
                          >
                            {m}
                          </span>
                        ))}
                      </div>
                      {testRes && (
                        <p
                          className={`mt-1.5 text-[11px] font-medium ${
                            testRes.ok ? "text-[#166534]" : "text-[#B91C1C]"
                          }`}
                        >
                          {testRes.ok ? "✓" : "✗"} {testRes.message}
                          {testRes.latency_ms > 0 ? ` (${testRes.latency_ms}ms)` : ""}
                        </p>
                      )}
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() => startEditProvider(p)}
                        className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1.5 text-xs font-medium transition ${
                          isEditing
                            ? "border-[#0F2942] bg-[#0F2942] text-white"
                            : "border-[#D5D0C3] bg-white text-[#0F2942] hover:bg-[#FAF9F5]"
                        }`}
                      >
                        {isEditing ? (
                          <>
                            <X className="h-3.5 w-3.5" />
                            收起
                          </>
                        ) : (
                          <>
                            <Pencil className="h-3.5 w-3.5" />
                            編輯
                          </>
                        )}
                      </button>
                      <button
                        type="button"
                        disabled={testingId === p.id}
                        onClick={() => void handleTestProvider(p)}
                        className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C3] bg-[#FAF9F5] px-3 py-1.5 text-xs font-medium text-[#0F2942] hover:bg-[#F3F1EA]"
                      >
                        {testingId === p.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Zap className="h-3.5 w-3.5" />
                        )}
                        測試連接
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDeleteProvider(p.id)}
                        className="rounded p-1.5 text-[#78808A] hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                        title="刪除提供商"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  {isEditing && (
                    <form
                      onSubmit={handleSaveEditProvider}
                      className="border-t border-[#E6E3DA] bg-[#FAF9F5] p-4 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-bold text-[#0F2942]">
                          編輯模型提供商 #{p.id}（可輪換 API 金鑰、更新 Base URL 與模型清單）
                        </span>
                        <label className="inline-flex items-center gap-1.5 text-xs font-medium text-[#0F2942]">
                          <input
                            type="checkbox"
                            checked={editEnabled}
                            onChange={(e) => setEditEnabled(e.target.checked)}
                            className="h-3.5 w-3.5 rounded border-[#D5D0C3]"
                          />
                          啟用此提供商
                        </label>
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                        <input
                          type="text"
                          required
                          value={editName}
                          onChange={(e) => setEditName(e.target.value)}
                          placeholder="顯示名稱"
                          className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs"
                        />
                        <select
                          value={editType}
                          onChange={(e) =>
                            setEditType(e.target.value as ProviderType)
                          }
                          className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 text-xs"
                        >
                          <option value="openai">openai</option>
                          <option value="anthropic">anthropic</option>
                          <option value="gemini">gemini</option>
                          <option value="openai_compatible">openai_compatible</option>
                          <option value="mock">mock</option>
                        </select>
                        <input
                          type="password"
                          value={editApiKey}
                          onChange={(e) => setEditApiKey(e.target.value)}
                          placeholder="新 API Key（留空則保留現有加密金鑰）"
                          autoComplete="off"
                          className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs"
                        />
                        <input
                          type="url"
                          value={editBaseUrl}
                          onChange={(e) => setEditBaseUrl(e.target.value)}
                          placeholder="Base URL（選填，留空則清空）"
                          className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs"
                        />
                        <input
                          type="text"
                          required
                          value={editModels}
                          onChange={(e) => setEditModels(e.target.value)}
                          placeholder="可用模型，逗號分隔"
                          className="rounded-md border border-[#D5D0C3] bg-white px-3 py-2 font-mono text-xs sm:col-span-2"
                        />
                      </div>
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="rounded border border-[#D5D0C3] bg-white px-3 py-1.5 text-xs text-[#525B65]"
                        >
                          取消
                        </button>
                        <button
                          type="submit"
                          disabled={savingEdit}
                          className="inline-flex items-center gap-1 rounded bg-[#0F2942] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#163B5E] disabled:opacity-50"
                        >
                          {savingEdit ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : (
                            <Save className="h-3 w-3" />
                          )}
                          儲存變更
                        </button>
                      </div>
                    </form>
                  )}
                </div>
              );
            })
          )}
        </div>
      </section>

      {/* 2. 5-Stage Routing Table */}
      <section className="overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-3.5">
          <div>
            <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#0F2942]">
              <Route className="h-4 w-4" />
              五階段獨立模型路由 (Stage Routing)
            </h2>
            <p className="text-xs text-[#525B65]">
              可為「新聞快篩」指定輕量低成本模型，同時為「藍圖／正卷／批改」指派高推理旗艦模型
            </p>
          </div>
          <button
            type="button"
            disabled={savingRouting}
            onClick={() => void handleSaveRouting()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B5E] disabled:opacity-50"
          >
            {savingRouting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Save className="h-3.5 w-3.5" />
            )}
            儲存全部路由
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E6E3DA] bg-[#F6F4EE] text-[#0F2942]">
                <th className="px-4 py-2.5 font-semibold">流水線階段</th>
                <th className="px-4 py-2.5 font-semibold">指派提供商</th>
                <th className="px-4 py-2.5 font-semibold">模型名稱</th>
                <th className="px-4 py-2.5 font-semibold">Temp</th>
                <th className="px-4 py-2.5 font-semibold">Max Tokens</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDEAE1]">
              {routes.map((route, idx) => {
                const label = LLM_STAGE_LABELS[route.stage];
                return (
                  <tr key={route.stage}>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-[#0F2942]">
                        {label?.nameZh || route.stage}
                      </div>
                      <div className="font-mono text-[10px] text-[#78808A]">
                        {route.stage}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={route.provider_id}
                        onChange={(e) => {
                          const pid = Number(e.target.value);
                          const prov = providers.find((p) => p.id === pid);
                          setRoutes((prev) =>
                            prev.map((r, i) =>
                              i === idx
                                ? {
                                    ...r,
                                    provider_id: pid,
                                    model_name:
                                      prov?.models?.[0] || r.model_name,
                                  }
                                : r
                            )
                          );
                        }}
                        className="rounded border border-[#D5D0C3] bg-white px-2.5 py-1.5 text-xs"
                      >
                        {providers.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name} ({p.provider_type}){p.is_enabled ? "" : " [已停用]"}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="text"
                        value={route.model_name}
                        onChange={(e) =>
                          setRoutes((prev) =>
                            prev.map((r, i) =>
                              i === idx
                                ? { ...r, model_name: e.target.value }
                                : r
                            )
                          )
                        }
                        className="w-44 rounded border border-[#D5D0C3] px-2.5 py-1.5 font-mono text-xs"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="1.5"
                        value={route.temperature}
                        onChange={(e) =>
                          setRoutes((prev) =>
                            prev.map((r, i) =>
                              i === idx
                                ? { ...r, temperature: Number(e.target.value) }
                                : r
                            )
                          )
                        }
                        className="w-20 rounded border border-[#D5D0C3] px-2 py-1.5 font-mono text-xs tabular-nums"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="number"
                        step="256"
                        min="256"
                        max="32768"
                        value={route.max_tokens}
                        onChange={(e) =>
                          setRoutes((prev) =>
                            prev.map((r, i) =>
                              i === idx
                                ? { ...r, max_tokens: Number(e.target.value) }
                                : r
                            )
                          )
                        }
                        className="w-24 rounded border border-[#D5D0C3] px-2 py-1.5 font-mono text-xs tabular-nums"
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* 3. Token & USD Cost Usage Summary */}
      {usage && (
        <section className="rounded-lg border border-[#E6E3DA] bg-white p-5">
          <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#0F2942]">
            <Activity className="h-4 w-4 text-[#0D9488]" />
            近 30 日模型呼叫與成本帳本
          </h2>
          <div className="mt-4 grid gap-3 sm:grid-cols-4">
            <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3.5">
              <div className="text-[11px] text-[#78808A]">總呼叫次數</div>
              <div className="mt-1 font-editorial text-xl font-bold text-[#0F2942] tabular-nums">
                {usage.total_calls.toLocaleString()}
              </div>
            </div>
            <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3.5">
              <div className="text-[11px] text-[#78808A]">Prompt Tokens</div>
              <div className="mt-1 font-editorial text-xl font-bold text-[#0F2942] tabular-nums">
                {usage.total_prompt_tokens.toLocaleString()}
              </div>
            </div>
            <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3.5">
              <div className="text-[11px] text-[#78808A]">Completion Tokens</div>
              <div className="mt-1 font-editorial text-xl font-bold text-[#0F2942] tabular-nums">
                {usage.total_completion_tokens.toLocaleString()}
              </div>
            </div>
            <div className="rounded-md border border-[#E6E3DA] bg-[#FAF9F5] p-3.5">
              <div className="text-[11px] text-[#78808A]">估算成本 (USD)</div>
              <div className="mt-1 font-editorial text-xl font-bold text-[#166534] tabular-nums">
                ${usage.total_cost_usd.toFixed(4)}
              </div>
            </div>
          </div>

          {usage.by_stage.length > 0 && (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E6E3DA] text-[#525B65]">
                    <th className="py-2 font-semibold">階段</th>
                    <th className="py-2 text-right font-semibold">呼叫次數</th>
                    <th className="py-2 text-right font-semibold">Prompt</th>
                    <th className="py-2 text-right font-semibold">Completion</th>
                    <th className="py-2 text-right font-semibold">成本 (USD)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EDEAE1] tabular-nums">
                  {usage.by_stage.map((s) => (
                    <tr key={s.stage}>
                      <td className="py-2 font-mono text-[#0F2942]">{s.stage}</td>
                      <td className="py-2 text-right">{s.calls}</td>
                      <td className="py-2 text-right">
                        {s.prompt_tokens.toLocaleString()}
                      </td>
                      <td className="py-2 text-right">
                        {s.completion_tokens.toLocaleString()}
                      </td>
                      <td className="py-2 text-right font-mono">
                        ${s.cost_usd.toFixed(4)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
