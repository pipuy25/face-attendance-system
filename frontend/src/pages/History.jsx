import { useCallback, useState } from "react";
import { api } from "../api";
import { useLoad } from "../components/useLoad.js";
import { clock, dayLabel, workDate } from "../lib/time.js";

export default function History() {
  const [query, setQuery] = useState(() => ({
    date_from: workDate(new Date(Date.now() - 6 * 86400000)),
    date_to: workDate(),
    employee_id: "",
  }));
  const { data: rows, error } = useLoad(useCallback(() => api.history(query), [query]));
  const { data: employees } = useLoad(useCallback(() => api.listEmployees(), []));
  const set = (name) => (e) => setQuery({ ...query, [name]: e.target.value });

  return (
    <>
      <h1>Lịch sử chấm công</h1>
      <div className="row card">
        <label>Từ ngày<input type="date" value={query.date_from} onChange={set("date_from")} /></label>
        <label>Đến ngày<input type="date" value={query.date_to} onChange={set("date_to")} /></label>
        <label>
          Nhân viên
          <select value={query.employee_id} onChange={set("employee_id")}>
            <option value="">Tất cả</option>
            {employees?.map((e) => <option key={e.id} value={e.id}>{e.code} {e.full_name}</option>)}
          </select>
        </label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {rows?.length === 0 && <p>Không có lượt chấm công nào trong khoảng ngày này. Thử nới rộng ngày.</p>}
      {rows?.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Ngày</th><th>Mã</th><th>Họ tên</th><th>Giờ vào</th><th>Giờ ra</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={`${r.work_date}-${r.employee_id}`}>
                  <td>{dayLabel(`${r.work_date}T12:00:00+07:00`)}</td>
                  <td>{r.employee_code}</td>
                  <td>{r.employee_name}</td>
                  <td className="time">{clock(r.check_in_at)}</td>
                  <td className="time">{clock(r.check_out_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
