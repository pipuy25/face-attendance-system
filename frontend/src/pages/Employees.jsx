import { useCallback, useRef, useState } from "react";
import { api, isMock } from "../api";
import Camera from "../components/Camera.jsx";
import { useLoad } from "../components/useLoad.js";

// Ảnh thay thế khi chạy mock trên máy không có camera.
const placeholderPhoto = () =>
  new Blob(['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 3"><rect width="4" height="3" fill="#c5ced9"/><circle cx="2" cy="1.3" r="0.6" fill="#56627a"/><path d="M0.9 3a1.1 0.9 0 0 1 2.2 0Z" fill="#56627a"/></svg>'], { type: "image/svg+xml" });

function EnrollPanel({ employee, onDone, onClose }) {
  const camera = useRef(null);
  const [photos, setPhotos] = useState([]);
  const [error, setError] = useState(null);

  async function take() {
    setError(null);
    let image = await camera.current.capture();
    if (!image && isMock) image = placeholderPhoto();
    if (!image) return setError("Camera chưa sẵn sàng, chờ một chút rồi bấm lại.");
    setPhotos((list) => [...list, { image, url: URL.createObjectURL(image) }]);
  }

  async function save() {
    try {
      await api.enrollFace(employee.id, photos.map((p) => p.image));
      onDone();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <section className="card enroll">
      <h2>Đăng ký khuôn mặt cho {employee.full_name}</h2>
      <p>Chụp 3 đến 5 ảnh: nhìn thẳng, hơi nghiêng trái, hơi nghiêng phải. Chỉ đăng ký khi nhân viên đã đồng ý.</p>
      <Camera ref={camera} />
      <ul className="shots">
        {photos.map((p, i) => (
          <li key={p.url}>
            <img src={p.url} alt={`Ảnh ${i + 1}`} />
            <button onClick={() => setPhotos((list) => list.filter((x) => x !== p))}>Xóa ảnh {i + 1}</button>
          </li>
        ))}
      </ul>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="row">
        <button disabled={photos.length >= 5} onClick={take}>Chụp ảnh ({photos.length}/5)</button>
        <button className="primary" disabled={photos.length < 3} onClick={save}>Lưu khuôn mặt</button>
        <button onClick={onClose}>Đóng</button>
      </div>
    </section>
  );
}

export default function Employees() {
  const { data, error, reload } = useLoad(useCallback(() => api.listEmployees(), []));
  const [form, setForm] = useState({ code: "", full_name: "", department: "" });
  const [formError, setFormError] = useState(null);
  const [enrolling, setEnrolling] = useState(null);

  const field = (name, label, extra) => (
    <label>
      {label}
      <input value={form[name]} onChange={(e) => setForm({ ...form, [name]: e.target.value })} {...extra} />
    </label>
  );

  async function add(event) {
    event.preventDefault();
    setFormError(null);
    try {
      await api.createEmployee(form);
      setForm({ code: "", full_name: "", department: "" });
      reload();
    } catch (e) {
      setFormError(e.message);
    }
  }

  async function toggle(employee) {
    try {
      await api.updateEmployee(employee.id, { is_active: !employee.is_active });
      reload();
    } catch (e) {
      setFormError(e.message);
    }
  }

  return (
    <>
      <h1>Nhân viên</h1>
      <form className="row card" onSubmit={add}>
        {field("code", "Mã nhân viên", { required: true, maxLength: 20 })}
        {field("full_name", "Họ tên", { required: true, maxLength: 120 })}
        {field("department", "Phòng ban", { maxLength: 80 })}
        <button className="primary">Thêm nhân viên</button>
      </form>
      {(formError || error) && <p className="error" role="alert">{formError || error}</p>}
      {enrolling && (
        <EnrollPanel
          key={enrolling.id}
          employee={enrolling}
          onClose={() => setEnrolling(null)}
          onDone={() => {
            setEnrolling(null);
            reload();
          }}
        />
      )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Mã</th><th>Họ tên</th><th>Phòng ban</th><th>Khuôn mặt</th><th>Trạng thái</th><th></th></tr>
          </thead>
          <tbody>
            {data?.map((e) => (
              <tr key={e.id} className={e.is_active ? undefined : "muted"}>
                <td>{e.code}</td>
                <td>{e.full_name}</td>
                <td>{e.department}</td>
                <td>{e.face_enrolled_at ? "Đã đăng ký" : "Chưa đăng ký"}</td>
                <td>{e.is_active ? "Đang làm" : "Đã nghỉ"}</td>
                <td className="row">
                  <button onClick={() => setEnrolling(e)}>{e.face_enrolled_at ? "Đăng ký lại" : "Đăng ký mặt"}</button>
                  <button onClick={() => toggle(e)}>{e.is_active ? "Cho nghỉ" : "Làm lại"}</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
