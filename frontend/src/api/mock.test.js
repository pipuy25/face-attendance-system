import { beforeEach, describe, expect, it } from "vitest";
import { createMockApi } from "./mock.js";
import { workDate } from "../lib/time.js";

let api;
beforeEach(() => {
  api = createMockApi();
});

const today = () => ({ date_from: workDate(), date_to: workDate() });

describe("chấm công", () => {
  it("chỉ cho vào một lần, ra một lần mỗi ngày", async () => {
    expect((await api.check({ action: "out", subject: 1 })).reason).toBe("not_checked_in");
    expect((await api.check({ action: "in", subject: 1 })).accepted).toBe(true);
    expect((await api.check({ action: "in", subject: 1 })).reason).toBe("already_checked_in");
    expect((await api.check({ action: "out", subject: 1 })).accepted).toBe(true);
    expect((await api.check({ action: "out", subject: 1 })).reason).toBe("already_checked_out");
  });

  it("từ chối người lạ và nhân viên đã nghỉ", async () => {
    expect((await api.check({ action: "in", subject: "unknown" })).reason).toBe("unknown");
    await api.updateEmployee(2, { is_active: false });
    expect((await api.check({ action: "in", subject: 2 })).reason).toBe("employee_inactive");
  });
});

describe("đối chiếu", () => {
  it("nhận nhầm thì hủy công cũ và ghi cho đúng người", async () => {
    const check = await api.check({ action: "in", subject: 1 });
    const result = await api.review(check.log_id, { verdict: "wrong", actual_employee_id: 2 });
    expect(result.voided_event_id).not.toBeNull();
    expect(result.new_event_id).not.toBeNull();
    const rows = await api.history(today());
    expect(rows.map((r) => r.employee_id)).toEqual([2]);
    expect((await api.stats()).wrong_matches).toBe(1);
  });

  it("không cho đối chiếu hai lần", async () => {
    const check = await api.check({ action: "in", subject: 1 });
    await api.review(check.log_id, { verdict: "correct" });
    await expect(api.review(check.log_id, { verdict: "correct" })).rejects.toThrow("đã được đối chiếu");
  });
});

describe("nhân viên", () => {
  it("không trùng mã và cần 3-5 ảnh khi đăng ký mặt", async () => {
    await expect(api.createEmployee({ code: "NV001", full_name: "A" })).rejects.toThrow("đã tồn tại");
    await expect(api.enrollFace(5, [1, 2])).rejects.toThrow("3 đến 5");
    expect((await api.enrollFace(5, [1, 2, 3])).face_enrolled_at).not.toBeNull();
  });
});
