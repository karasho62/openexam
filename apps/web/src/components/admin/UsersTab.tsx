"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Save,
  Users,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { formatDateHK } from "@/lib/exam-utils";
import type { UserRole, UserSummary } from "@/lib/types";

interface EditableRow {
  role: UserRole;
  daily_grade_quota: number;
  daily_gen_quota: number;
  is_active: boolean;
}

export function UsersTab() {
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [edits, setEdits] = useState<Record<number, EditableRow>>({});
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.adminListUsers();
      setUsers(res.items);
      const nextEdits: Record<number, EditableRow> = {};
      for (const u of res.items) {
        nextEdits[u.id] = {
          role: u.role,
          daily_grade_quota: u.daily_grade_quota,
          daily_gen_quota: u.daily_gen_quota,
          is_active: u.is_active ?? true,
        };
      }
      setEdits(nextEdits);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "載入用戶列表失敗。");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const handleSave = async (u: UserSummary) => {
    const row = edits[u.id];
    if (!row) return;
    setSavingId(u.id);
    setError(null);
    setSavedNotice(null);
    try {
      const updated = await api.adminUpdateUser(u.id, {
        role: row.role,
        daily_grade_quota: Math.max(0, Number(row.daily_grade_quota) || 0),
        daily_gen_quota: Math.max(0, Number(row.daily_gen_quota) || 0),
        is_active: row.is_active,
      });
      setUsers((prev) =>
        prev.map((item) => (item.id === u.id ? updated : item))
      );
      setSavedNotice(`已更新 ${updated.email} 的角色與每日配額。`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "更新用戶設定失敗。");
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="space-y-4">
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {savedNotice && (
        <div className="flex items-center gap-2 rounded-lg border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-3 text-xs text-[#166534]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{savedNotice}</span>
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-[#E6E3DA] bg-white">
        <div className="flex items-center justify-between border-b border-[#E6E3DA] bg-[#FAF9F5] px-5 py-3.5">
          <div>
            <h2 className="flex items-center gap-1.5 font-editorial text-base font-bold text-[#0F2942]">
              <Users className="h-4 w-4" />
              註冊用戶與每日伺服器配額管理 ({users.length})
            </h2>
            <p className="text-xs text-[#525B65]">
              管理 RBAC 角色（user / admin）、每日 AI 批改與出卷配額及帳號啟用狀態
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadUsers()}
            className="inline-flex items-center gap-1 text-xs text-[#0F2942] hover:underline"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} />
            刷新
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E6E3DA] bg-[#F6F4EE] text-[#0F2942]">
                <th className="px-4 py-2.5 font-semibold">用戶</th>
                <th className="px-4 py-2.5 font-semibold">角色 (Role)</th>
                <th className="px-4 py-2.5 font-semibold">每日批改配額</th>
                <th className="px-4 py-2.5 font-semibold">每日出卷配額</th>
                <th className="px-4 py-2.5 font-semibold">狀態</th>
                <th className="px-4 py-2.5 font-semibold">註冊日期</th>
                <th className="px-4 py-2.5 text-right font-semibold">儲存</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDEAE1]">
              {loading && users.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#78808A]">
                    載入中...
                  </td>
                </tr>
              ) : (
                users.map((u) => {
                  const row = edits[u.id] ?? {
                    role: u.role,
                    daily_grade_quota: u.daily_grade_quota,
                    daily_gen_quota: u.daily_gen_quota,
                    is_active: u.is_active ?? true,
                  };
                  return (
                    <tr key={u.id} className="hover:bg-[#FAF9F5]/60">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-[#0F2942]">
                          {u.display_name}
                        </div>
                        <div className="font-mono text-[11px] text-[#78808A]">
                          {u.email}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <select
                          value={row.role}
                          onChange={(e) =>
                            setEdits((prev) => ({
                              ...prev,
                              [u.id]: {
                                ...row,
                                role: e.target.value as UserRole,
                              },
                            }))
                          }
                          className="rounded border border-[#D5D0C3] bg-white px-2 py-1 text-xs font-medium"
                        >
                          <option value="user">user</option>
                          <option value="admin">admin</option>
                        </select>
                      </td>
                      <td className="px-4 py-3">
                        <input
                          type="number"
                          min={0}
                          max={500}
                          value={row.daily_grade_quota}
                          onChange={(e) =>
                            setEdits((prev) => ({
                              ...prev,
                              [u.id]: {
                                ...row,
                                daily_grade_quota: Number(e.target.value),
                              },
                            }))
                          }
                          className="w-20 rounded border border-[#D5D0C3] px-2 py-1 font-mono text-xs tabular-nums"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={row.daily_gen_quota}
                          onChange={(e) =>
                            setEdits((prev) => ({
                              ...prev,
                              [u.id]: {
                                ...row,
                                daily_gen_quota: Number(e.target.value),
                              },
                            }))
                          }
                          className="w-20 rounded border border-[#D5D0C3] px-2 py-1 font-mono text-xs tabular-nums"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <label className="inline-flex cursor-pointer items-center gap-1.5">
                          <input
                            type="checkbox"
                            checked={row.is_active}
                            onChange={(e) =>
                              setEdits((prev) => ({
                                ...prev,
                                [u.id]: { ...row, is_active: e.target.checked },
                              }))
                            }
                            className="h-3.5 w-3.5 accent-[#166534]"
                          />
                          <span
                            className={
                              row.is_active
                                ? "text-[#166534]"
                                : "text-[#B91C1C]"
                            }
                          >
                            {row.is_active ? "啟用" : "停用"}
                          </span>
                        </label>
                      </td>
                      <td className="px-4 py-3 text-[11px] text-[#78808A] tabular-nums">
                        {formatDateHK(u.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          disabled={savingId === u.id}
                          onClick={() => void handleSave(u)}
                          className="inline-flex items-center gap-1 rounded bg-[#0F2942] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#163B5E] disabled:opacity-50"
                        >
                          {savingId === u.id ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : (
                            <Save className="h-3 w-3" />
                          )}
                          更新
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
