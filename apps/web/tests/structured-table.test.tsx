import React from "react";
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { StructuredTableView } from "@/components/StructuredTableView";
import type { StructuredTable } from "@/lib/types";

afterEach(() => {
  cleanup();
});

describe("StructuredTableView", () => {
  const fictionalTable: StructuredTable = {
    table_id: "tbl_fictional_1",
    title: "甲區長者醫療券模擬使用分布",
    is_fictional: true,
    unit_note: "單位：萬港元（虛構練習數據）",
    columns: ["服務類別", "2024 年", "2025 年"],
    rows: [
      ["基層西醫", 1200, 1450],
      ["牙科服務", 800, 950],
      ["總計", 2000, 2400],
    ],
    total_row_index: 2,
  };

  const officialTable: StructuredTable = {
    table_id: "tbl_official_1",
    title: "香港政府財政儲備背景概覽",
    is_fictional: false,
    unit_note: "單位：億港元",
    columns: ["財政年度", "結餘"],
    rows: [
      ["2023-24", "7,346"],
      ["2024-25", "6,850"],
    ],
  };

  it("renders fictional badge, unit note, columns, rows, and total row emphasis", () => {
    const { container } = render(<StructuredTableView table={fictionalTable} />);

    expect(screen.getByText("甲區長者醫療券模擬使用分布")).toBeTruthy();
    expect(screen.getByText("虛構練習數據")).toBeTruthy();
    expect(screen.getByText("單位：萬港元（虛構練習數據）")).toBeTruthy();

    expect(screen.getByText("服務類別")).toBeTruthy();
    expect(screen.getByText("基層西醫")).toBeTruthy();
    expect(screen.getByText("1,450")).toBeTruthy();
    expect(screen.getByText("總計")).toBeTruthy();

    const totalRow = container.querySelector('tr[data-total-row="true"]');
    expect(totalRow).not.toBeNull();
    expect(totalRow?.textContent).toContain("2,400");
  });

  it("renders official badge when is_fictional is false", () => {
    const { container } = render(<StructuredTableView table={officialTable} />);

    expect(screen.getByText("官方背景數據")).toBeTruthy();
    expect(screen.queryByText("虛構練習數據")).toBeNull();
    expect(screen.getByText("7,346")).toBeTruthy();

    const totalRow = container.querySelector('tr[data-total-row="true"]');
    expect(totalRow).toBeNull();
  });
});
