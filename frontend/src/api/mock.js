// Backend giả chạy trong trình duyệt. Dữ liệu trả về có cùng hình dạng với
// backend/app/schemas.py, quy tắc vào/ra giống backend/app/service.py.
import { MESSAGES } from "./messages.js";
import { workDate } from "../lib/time.js";

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail);
    this.status = status;
  }
}

const THRESHOLD = 0.60;
const WINDOW_DAYS = 7;

const at = (daysAgo, hour, minute) => {
  const d = new Date();
  d.setDate(d.getDate() - daysAgo);
  d.setHours(hour, minute, 0, 0);
  return d.toISOString();
};

export function createMockApi() {
  const employees = [
    ["NV001", "Nguyễn Minh Anh", "Kế toán"],
    ["NV002", "Trần Quốc Bảo", "Kho"],
    ["NV003", "Lê Thu Hà", "Bán hàng"],
    ["NV004", "Phạm Đức Long", "Kỹ thuật"],
    ["NV005", "Đỗ Khánh Vy", "Bán hàng"],
  ].map(([code, full_name, department], i) => ({
    id: i + 1,
    code,
    full_name,
    department,
    is_active: true,
    face_enrolled_at: i === 4 ? null : at(20, 9, 0),
  }));
  const logs = [];
  const events = [];

  const byId = (id) => {
    const found = employees.find((e) => e.id === Number(id));
    if (!found) throw new ApiError(404, "Không tìm thấy nhân viên");
    return found;
  };
  const activeEvent = (employeeId, date, action) =>
    events.find((e) => e.employee_id === employeeId && e.work_date === date && e.action === action && !e.voided_at);

  function rule(employee, action, date) {
    if (!employee.is_active) return "employee_inactive";
    const hasIn = activeEvent(employee.id, date, "in");
    if (action === "in") return hasIn ? "already_checked_in" : "ok";
    if (!hasIn) return "not_checked_in";
    return activeEvent(employee.id, date, "out") ? "already_checked_out" : "ok";
  }

  function record({ employee, outcome, action, when, score, review = "pending" }) {
    const date = workDate(new Date(when));
    const reason = employee ? rule(employee, action, date) : outcome;
    const log = {
      id: logs.length + 1,
      created_at: when,
      action,
      outcome,
      employee_id: employee?.id ?? null,
      score,
      threshold: THRESHOLD,
      latency_ms: 180 + ((logs.length * 37) % 240),
      reason,
      review_status: review,
      actual_employee_id: null,
      review_note: null,
      reviewed_at: review === "pending" ? null : when,
    };
    logs.push(log);
    if (reason === "ok") {
      events.push({ id: events.length + 1, employee_id: employee.id, action, work_date: date, occurred_at: when, log_id: log.id, voided_at: null });
    }
    return log;
  }

  // Vài ngày lịch sử mẫu.
  for (let day = 4; day >= 1; day--) {
    for (const [i, employee] of employees.slice(0, 4).entries()) {
      record({ employee, outcome: "matched", action: "in", when: at(day, 7, 50 + i * 3), score: 0.71 + i * 0.04, review: "correct" });
      record({ employee, outcome: "matched", action: "out", when: at(day, 17, 5 + i * 4), score: 0.69 + i * 0.05, review: day > 1 ? "correct" : "pending" });
    }
  }
  record({ employee: null, outcome: "unknown", action: "in", when: at(1, 8, 31), score: 0.41 });

  return {
    async check({ action, subject }) {
      const when = new Date().toISOString();
      let employee = null;
      let outcome = subject;
      let score = null;
      if (typeof subject === "number") {
        employee = byId(subject);
        outcome = "matched";
        score = 0.82;
      } else if (subject === "unknown") {
        score = 0.34;
      }
      const log = record({ employee, outcome, action, when, score });
      return {
        accepted: log.reason === "ok",
        reason: log.reason,
        message: MESSAGES[log.reason],
        log_id: log.id,
        action,
        occurred_at: when,
        employee_code: employee?.code ?? null,
        employee_name: employee?.full_name ?? null,
        score,
      };
    },
    async listEmployees() {
      return employees.map((e) => ({ ...e }));
    },
    async createEmployee({ code, full_name, department }) {
      if (!/^[A-Za-z0-9_-]{1,20}$/.test(code)) throw new ApiError(422, "Mã nhân viên chỉ gồm chữ, số, gạch nối (tối đa 20 ký tự)");
      if (!full_name?.trim()) throw new ApiError(422, "Cần nhập họ tên");
      if (employees.some((e) => e.code === code)) throw new ApiError(409, "Mã nhân viên đã tồn tại");
      const employee = { id: employees.length + 1, code, full_name: full_name.trim(), department: department || null, is_active: true, face_enrolled_at: null };
      employees.push(employee);
      return { ...employee };
    },
    async updateEmployee(id, patch) {
      return { ...Object.assign(byId(id), patch) };
    },
    async enrollFace(id, images) {
      if (images.length < 3 || images.length > 5) throw new ApiError(422, "Cần từ 3 đến 5 ảnh khuôn mặt");
      const employee = byId(id);
      employee.face_enrolled_at = new Date().toISOString();
      return { ...employee };
    },
    async history({ date_from, date_to, employee_id }) {
      const days = new Map();
      for (const event of events) {
        if (event.voided_at || event.work_date < date_from || event.work_date > date_to) continue;
        if (employee_id && event.employee_id !== Number(employee_id)) continue;
        const employee = byId(event.employee_id);
        const key = `${event.work_date}|${employee.code}`;
        const row = days.get(key) ?? {
          employee_id: employee.id,
          employee_code: employee.code,
          employee_name: employee.full_name,
          work_date: event.work_date,
          check_in_at: null,
          check_out_at: null,
        };
        row[event.action === "in" ? "check_in_at" : "check_out_at"] = event.occurred_at;
        days.set(key, row);
      }
      return [...days.values()].sort((a, b) => b.work_date.localeCompare(a.work_date) || a.employee_code.localeCompare(b.employee_code));
    },
    async listLogs({ review_status, limit = 50 } = {}) {
      return logs
        .filter((l) => !review_status || l.review_status === review_status)
        .reverse()
        .slice(0, limit)
        .map((l) => ({ ...l }));
    },
    async review(logId, { verdict, actual_employee_id = null, note = null }) {
      const log = logs.find((l) => l.id === Number(logId));
      if (!log) throw new ApiError(404, "Không tìm thấy lượt nhận diện");
      if (log.review_status !== "pending") throw new ApiError(409, "Lượt này đã được đối chiếu");
      let actual = null;
      if (actual_employee_id !== null) {
        if (verdict === "correct") throw new ApiError(409, "Chỉ nhập người thật khi kết quả sai");
        if (actual_employee_id === log.employee_id) throw new ApiError(409, "Người thật trùng với người hệ thống đã nhận");
        actual = byId(actual_employee_id);
      } else if (verdict === "wrong" && log.outcome !== "matched") {
        throw new ApiError(409, "Hệ thống không nhận ra ai: hãy chọn người thật");
      }
      Object.assign(log, { review_status: verdict, actual_employee_id, review_note: note, reviewed_at: new Date().toISOString() });
      let voided_event_id = null;
      let new_event_id = null;
      if (verdict === "wrong") {
        const event = events.find((e) => e.log_id === log.id && !e.voided_at);
        if (event) {
          event.voided_at = log.reviewed_at;
          voided_event_id = event.id;
        }
        const date = workDate(new Date(log.created_at));
        if (actual && rule(actual, log.action, date) === "ok") {
          new_event_id = events.length + 1;
          events.push({ id: new_event_id, employee_id: actual.id, action: log.action, work_date: date, occurred_at: log.created_at, log_id: log.id, voided_at: null });
        }
      }
      return { log: { ...log }, voided_event_id, new_event_id };
    },
    async stats() {
      const since = new Date(Date.now() - WINDOW_DAYS * 86400000).toISOString();
      const recent = logs.filter((l) => l.created_at >= since);
      const reviewed = recent.filter((l) => l.outcome === "matched" && l.review_status !== "pending");
      const wrong = reviewed.filter((l) => l.review_status === "wrong");
      return {
        window_days: WINDOW_DAYS,
        total: recent.length,
        pending_review: recent.filter((l) => l.review_status === "pending").length,
        reviewed_matches: reviewed.length,
        wrong_matches: wrong.length,
        false_rejects: recent.filter((l) => l.outcome === "unknown" && l.review_status === "wrong").length,
        wrong_match_ratio: reviewed.length ? wrong.length / reviewed.length : null,
      };
    },
  };
}
