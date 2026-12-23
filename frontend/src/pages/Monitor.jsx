import { useCallback } from "react";
import { api } from "../api";
import { useLoad } from "../components/useLoad.js";

// Ngưỡng minh họa, giống gợi ý trong backend/README.md. Cảnh báo thật do Grafana gửi.
const MAX_RATIO = 0.05;
const MIN_REVIEWED = 20;

export default function Monitor() {
  const { data: s, error } = useLoad(useCallback(() => api.stats(), []));
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!s) return <p>Đang tải số liệu…</p>;

  const ratio = s.wrong_match_ratio;
  const enough = s.reviewed_matches >= MIN_REVIEWED;
  const alarm = enough && ratio > MAX_RATIO;
  const tiles = [
    ["Tỷ lệ nhận sai", ratio === null ? "Chưa có" : `${(ratio * 100).toFixed(1)}%`, `${s.wrong_matches} sai trên ${s.reviewed_matches} lượt đã đối chiếu`],
    ["Từ chối nhầm", s.false_rejects, "nhân viên thật mà hệ thống không nhận ra"],
    ["Chờ đối chiếu", s.pending_review, "lượt chưa được xác nhận"],
    ["Lượt nhận diện", s.total, `trong ${s.window_days} ngày gần nhất`],
  ];

  return (
    <>
      <h1>Giám sát chất lượng nhận diện</h1>
      <p className={alarm ? "banner bad" : "banner"} role="status">
        {alarm
          ? `Tỷ lệ nhận sai vượt ${MAX_RATIO * 100}%. Kiểm tra ánh sáng tại camera và đăng ký lại các khuôn mặt hay bị nhầm.`
          : enough
            ? `Tỷ lệ nhận sai đang dưới ngưỡng ${MAX_RATIO * 100}%.`
            : `Cần ít nhất ${MIN_REVIEWED} lượt đã đối chiếu để đánh giá ngưỡng (hiện có ${s.reviewed_matches}).`}
      </p>
      <dl className="tiles">
        {tiles.map(([label, value, note]) => (
          <div key={label} className="card">
            <dt>{label}</dt>
            <dd>{value}</dd>
            <dd className="note">{note}</dd>
          </div>
        ))}
      </dl>
      <p>Biểu đồ theo thời gian nằm ở Grafana, lấy số liệu từ <code>/metrics</code> của backend.</p>
    </>
  );
}
