import { useEffect, useState } from "react";
import { getAdminKey, isMock, setAdminKey } from "./api";
import Kiosk from "./pages/Kiosk.jsx";
import Employees from "./pages/Employees.jsx";
import History from "./pages/History.jsx";
import Review from "./pages/Review.jsx";
import Monitor from "./pages/Monitor.jsx";

const PAGES = [
  { path: "", label: "Chấm công", Page: Kiosk },
  { path: "nhan-vien", label: "Nhân viên", Page: Employees },
  { path: "lich-su", label: "Lịch sử", Page: History },
  { path: "doi-chieu", label: "Đối chiếu", Page: Review },
  { path: "giam-sat", label: "Giám sát", Page: Monitor },
];

const currentPath = () => window.location.hash.replace(/^#\/?/, "");

export default function App() {
  const [path, setPath] = useState(currentPath);
  const [key, setKey] = useState(getAdminKey);

  useEffect(() => {
    const onChange = () => setPath(currentPath());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const { Page, path: active } = PAGES.find((p) => p.path === path) ?? PAGES[0];
  const needsKey = !isMock && active !== "";

  return (
    <>
      <header className="topbar">
        <strong className="brand">Chấm công khuôn mặt</strong>
        <nav aria-label="Màn hình">
          {PAGES.map((p) => (
            <a key={p.path} href={`#/${p.path}`} aria-current={p.path === active ? "page" : undefined}>
              {p.label}
            </a>
          ))}
        </nav>
        {isMock && <span className="mock-tag">Dữ liệu mẫu</span>}
      </header>
      <main>
        {needsKey && (
          <label className="admin-key">
            Khóa quản trị
            <input
              type="password"
              value={key}
              onChange={(e) => {
                setKey(e.target.value);
                setAdminKey(e.target.value);
              }}
            />
          </label>
        )}
        <Page key={`${active}:${needsKey ? key : ""}`} />
      </main>
    </>
  );
}
