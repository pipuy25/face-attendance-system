import { useCallback, useState } from "react";
import { api } from "../api";
import { OUTCOMES } from "../api/messages.js";
import { useLoad } from "../components/useLoad.js";
import { clock, dayLabel } from "../lib/time.js";

function Row({ log, employees, onReview }) {
  const [actual, setActual] = useState("");
  const who = employees.find((e) => e.id === log.employee_id);
  const matched = log.outcome === "matched";

  return (
    <tr>
      <td>{dayLabel(log.created_at)} {clock(log.created_at)}</td>
      <td>{log.action === "in" ? "Vào" : "Ra"}</td>
      <td>{who ? `${who.code} ${who.full_name}` : OUTCOMES[log.outcome]}</td>
      <td>{log.score === null ? "" : log.score.toFixed(2)}</td>
      <td className="row">
        {matched && <button onClick={() => onReview(log, { verdict: "correct" })}>Đúng người</button>}
        {!matched && <button onClick={() => onReview(log, { verdict: "correct" })}>Từ chối đúng</button>}
        <select aria-label="Người thật" value={actual} onChange={(e) => setActual(e.target.value)}>
          <option value="">{matched ? "Người thật (nếu biết)" : "Người thật là ai?"}</option>
          {employees.filter((e) => e.id !== log.employee_id).map((e) => (
            <option key={e.id} value={e.id}>{e.code} {e.full_name}</option>
          ))}
        </select>
        <button
          disabled={!matched && !actual}
          onClick={() => onReview(log, { verdict: "wrong", actual_employee_id: actual ? Number(actual) : null })}
        >
          {matched ? "Nhận sai" : "Là nhân viên"}
        </button>
      </td>
    </tr>
  );
}

export default function Review() {
  const logs = useLoad(useCallback(() => api.listLogs({ review_status: "pending", limit: 50 }), []));
  const employees = useLoad(useCallback(() => api.listEmployees(), []));
  const [error, setError] = useState(null);

  async function review(log, body) {
    setError(null);
    try {
      await api.review(log.id, body);
      logs.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <>
      <h1>Đối chiếu kết quả nhận diện</h1>
      <p>Xác nhận từng lượt để hệ thống tính được tỷ lệ nhận sai. Đánh dấu sai sẽ hủy lượt chấm công đó.</p>
      {(error || logs.error) && <p className="error" role="alert">{error || logs.error}</p>}
      {logs.data?.length === 0 && <p>Đã đối chiếu hết.</p>}
      {logs.data?.length > 0 && employees.data && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Thời điểm</th><th>Lượt</th><th>Hệ thống nhận là</th><th>Điểm giống</th><th>Đối chiếu</th></tr></thead>
            <tbody>
              {logs.data.map((log) => <Row key={log.id} log={log} employees={employees.data} onReview={review} />)}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
