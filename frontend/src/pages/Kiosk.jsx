import { useCallback, useEffect, useRef, useState } from "react";
import { api, isMock } from "../api";
import Camera from "../components/Camera.jsx";
import { useLoad } from "../components/useLoad.js";
import { clock, dayLabel } from "../lib/time.js";

function Now() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="now">
      <span className="now-time">{clock(now)}</span>
      <span>{dayLabel(now)}</span>
    </div>
  );
}

/** Thẻ chấm công: hai ô đóng dấu giờ vào và giờ ra của lượt vừa rồi. */
function TimeCard({ result, stamps }) {
  return (
    <section className="card timecard" aria-live="polite">
      <h2>{result?.employee_name ?? "Thẻ chấm công"}</h2>
      <div className="stamps">
        {[
          ["in", "Giờ vào"],
          ["out", "Giờ ra"],
        ].map(([action, label]) => (
          <div key={action} className="slot">
            <span>{label}</span>
            {stamps[action] ? (
              <span key={stamps[action]} className="stamp">{clock(stamps[action])}</span>
            ) : (
              <span className="empty">--:--</span>
            )}
          </div>
        ))}
      </div>
      <p className={result ? (result.accepted ? "verdict ok" : "verdict bad") : "verdict"}>
        {result ? result.message : "Nhìn thẳng vào camera rồi bấm Chấm vào hoặc Chấm ra."}
      </p>
    </section>
  );
}

export default function Kiosk() {
  const camera = useRef(null);
  const [result, setResult] = useState(null);
  const [stamps, setStamps] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [subject, setSubject] = useState("1");
  const { data: employees } = useLoad(useCallback(() => (isMock ? api.listEmployees() : Promise.resolve([])), []));

  async function check(action) {
    setBusy(true);
    setError(null);
    try {
      const image = isMock ? null : await camera.current.capture();
      if (!isMock && !image) throw new Error("Camera chưa sẵn sàng, chờ một chút rồi bấm lại.");
      const who = /^\d+$/.test(subject) ? Number(subject) : subject;
      const next = await api.check({ action, image, subject: who });
      setStamps((old) => {
        const same = next.employee_code && next.employee_code === result?.employee_code ? old : {};
        return next.accepted ? { ...same, [action]: next.occurred_at } : same;
      });
      setResult(next);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="kiosk">
      <Camera ref={camera} />
      <div className="kiosk-side">
        <Now />
        <div className="actions">
          <button className="primary big" disabled={busy} onClick={() => check("in")}>Chấm vào</button>
          <button className="big" disabled={busy} onClick={() => check("out")}>Chấm ra</button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <TimeCard result={result} stamps={stamps} />
        {isMock && (
          <label className="demo">
            Giả lập người đứng trước camera
            <select value={subject} onChange={(e) => setSubject(e.target.value)}>
              {employees?.map((e) => (
                <option key={e.id} value={e.id}>{e.code} {e.full_name}</option>
              ))}
              <option value="unknown">Người lạ</option>
              <option value="no_face">Không thấy mặt</option>
              <option value="multiple_faces">Nhiều người cùng lúc</option>
            </select>
          </label>
        )}
      </div>
    </div>
  );
}
