import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";

/** Khung camera. ref.capture() trả về một ảnh JPEG (Blob) hoặc null. */
const Camera = forwardRef(function Camera(_, ref) {
  const video = useRef(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let stream;
    let closed = false;
    navigator.mediaDevices
      ?.getUserMedia({ video: { facingMode: "user" }, audio: false })
      .then((s) => {
        if (closed) return s.getTracks().forEach((t) => t.stop());
        stream = s;
        video.current.srcObject = s;
      })
      .catch(() => setError("Không mở được camera. Hãy cho phép trình duyệt dùng camera rồi tải lại trang."));
    if (!navigator.mediaDevices) setError("Trình duyệt chỉ mở camera trên localhost hoặc HTTPS.");
    return () => {
      closed = true;
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  useImperativeHandle(ref, () => ({
    capture() {
      const v = video.current;
      if (!v?.videoWidth) return Promise.resolve(null);
      const canvas = document.createElement("canvas");
      canvas.width = v.videoWidth;
      canvas.height = v.videoHeight;
      canvas.getContext("2d").drawImage(v, 0, 0);
      return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    },
  }));

  return (
    <div className="camera">
      <video ref={video} autoPlay muted playsInline aria-label="Hình từ camera" />
      <div className="face-guide" aria-hidden="true" />
      {error && <p className="camera-error">{error}</p>}
    </div>
  );
});

export default Camera;
