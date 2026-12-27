"use strict";

const byId = (id) => document.getElementById(id);
const fmt = (number, decimals = 2) => number.toFixed(decimals).replace(".", ",");
const threshold = () => Number(byId("threshold").value) / 100;
const presetButtons = document.querySelectorAll("[data-t]");
const rows = byId("rows");
const photo = byId("photo");
const video = byId("video");

let personal = false;
let samples = [];
let current = 0;
let loading = false;
let loadError = false;
let photos = [];
let verification = null;
let stream = null;
let generation = 0;
let operation = "";
let pendingRequest;

function setBadge(node, text, state) {
  node.textContent = text;
  node.className = "badge " + state;
}

function showViewer(subject, label, decision, detail, src, status = "neutral", busy = false) {
  const score = personal ? verification?.score : samples[current]?.score;
  const ring = byId("scoreRing");
  ring.hidden = busy || !Number.isFinite(score);
  if (!ring.hidden) {
    ring.textContent = fmt(score);
    ring.style.setProperty("--score", Math.max(0, score * 100) + "%");
    ring.style.color = score >= threshold() ? "var(--mint)" : "#e2b2ff";
  }
  const idle = personal && !src && !stream && !busy;
  byId("hologram").hidden = !idle;
  photo.classList.toggle("idle", idle);
  photo.classList.toggle("live", !!stream);
  byId("subject").textContent = idle ? "Camera đang tắt" : subject;
  setBadge(byId("flag"), label, status);
  byId("decision").textContent = decision;
  byId("detail").textContent = detail;
  const image = byId("selected");
  image.hidden = !src;
  if (!src) image.removeAttribute("src");
  else if (image.getAttribute("src") !== src) image.src = src;
  photo.classList.toggle("success", status === "good");
  photo.classList.toggle("failed", status === "bad");
  photo.classList.toggle("scanning", busy);
  if (busy || !src) photo.classList.remove("preview");
  byId("viewer").setAttribute("aria-busy", String(busy));
}

function revealViewer() {
  if (matchMedia("(max-width: 900px)").matches && !document.body.classList.contains("expanded")) {
    byId("viewer").scrollIntoView({
      block: "start",
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }
}

// One visual sweep on selection or completion, without delaying the actual result.
function highlight() {
  if (byId("selected").hidden || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  photo.classList.remove("preview");
  void photo.offsetWidth;
  photo.classList.add("preview");
}
photo.addEventListener("animationend", () => photo.classList.remove("preview"));

function subjectName(i) {
  return samples[i].truth || "Khách " + (i - 2);
}

function probeUrl(i) {
  return i < 3 ? "/portrait/" + i + "/3" : "/portrait/3/" + (i - 3);
}

function populateSamples() {
  const refs = byId("refs");
  if (!refs.children.length) {
    for (let i = 0; i < 3; i++) {
      const group = document.createElement("div");
      group.className = "ref";
      group.textContent = subjectName(i);
      ["Chính diện", "Nghiêng trái", "Nghiêng phải"].forEach((pose, j) => {
        const img = new Image();
        img.alt = pose;
        img.src = "/portrait/" + i + "/" + j;
        group.append(img);
      });
      refs.append(group);
    }
  }
  byId("enrolled").hidden = false;
  samples.forEach((row, i) => {
    let item = rows.children[i];
    if (!item) {
      item = byId("item").content.firstElementChild.cloneNode(true);
      item.querySelector("img").src = probeUrl(i);
      item.onclick = () => {
        current = i;
        draw();
        revealViewer();
        if (!loading) highlight();
      };
      rows.append(item);
    }
    item.querySelector("b").textContent = subjectName(i);
    item.querySelector(".score").textContent = fmt(row.score, 3);
    item.querySelector("i").style.width = Math.max(0, row.score * 100) + "%";
  });
}

function comparison(score) {
  return "Cosine " + fmt(score, 4) + (score >= threshold() ? " ≥ " : " < ") + fmt(threshold());
}

function drawSamples() {
  const active = samples[current];
  if (loading) {
    showViewer(
      active ? subjectName(current) : "Ảnh kiểm tra",
      "Đang xử lý",
      "Đang nhận diện",
      "Trích đặc trưng và đối chiếu 3 hồ sơ…",
      active ? probeUrl(current) : null,
      "neutral",
      true,
    );
    byId("msg").textContent = active
      ? "Đang cập nhật kết quả…"
      : "Lần đầu cần tải khoảng 136 MB ảnh từ Figshare. Các lần sau sẽ dùng dữ liệu trên máy.";
    return;
  }
  if (!active) {
    showViewer(
      "Ảnh kiểm tra",
      "Chưa có dữ liệu",
      "Chưa tải được mẫu",
      "Hãy thử chạy lại mô hình.",
      null,
      "bad",
    );
    byId("msg").textContent = "Kiểm tra kết nối Figshare và cửa sổ máy chủ.";
    return;
  }
  let hits = 0,
    falseAccepts = 0,
    falseRejects = 0,
    wrongId = 0;
  samples.forEach((row, i) => {
    const result = row.score >= threshold() ? row.candidate : null;
    const correct = result === row.truth;
    if (row.truth) {
      if (correct) hits++;
      else if (result) wrongId++;
      else falseRejects++;
    } else if (result) falseAccepts++;
    const item = rows.children[i];
    item.setAttribute("aria-pressed", String(i === current));
    setBadge(item.querySelector(".badge"), result || "Từ chối", correct ? "good" : "bad");
    if (i === current) {
      showViewer(
        subjectName(i),
        correct ? "Đúng nhãn" : "Sai nhãn",
        result ? "Nhận diện " + result : "Từ chối nhận diện",
        comparison(row.score),
        probeUrl(i),
        correct ? "good" : "bad",
      );
    }
  });
  byId("correct").textContent = hits;
  for (const [id, count] of [
    ["fa", falseAccepts],
    ["fr", falseRejects],
  ]) {
    byId(id).textContent = count;
    byId(id).classList.toggle("warn", count > 0);
  }
  const mistakes = falseAccepts + falseRejects + wrongId;
  const note = mistakes
    ? mistakes + " quyết định sai" + (wrongId ? " (gán sai mã: " + wrongId + ")" : "") + "."
    : "7/7 quyết định đúng.";
  byId("msg").textContent = loadError
    ? "Chạy lại thất bại. Đang hiển thị kết quả lần trước."
    : note + " Chọn một hàng để xem ảnh.";
}

async function run() {
  if (loading || personal) return;
  loading = true;
  byId("run").disabled = true;
  byId("run").querySelector("span").textContent = "Đang xử lý…";
  byId("sample").setAttribute("aria-busy", "true");
  draw();
  try {
    const response = await fetch("/sample");
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (data.rows.length !== 7 || !data.rows.every((row) => Number.isFinite(row.score))) throw new Error();
    samples = data.rows;
    populateSamples();
    byId("time").textContent = "Trung vị " + fmt(data.timing.p50_ms, 1) + " ms / lượt";
    loadError = false;
  } catch {
    loadError = true;
  } finally {
    loading = false;
    byId("run").disabled = false;
    byId("run").querySelector("span").textContent = "Chạy lại mô hình";
    byId("sample").setAttribute("aria-busy", "false");
    draw();
    if (!personal && !loadError) highlight();
  }
}

function draw() {
  const t = threshold();
  byId("val").textContent = fmt(t);
  byId("threshold").setAttribute("aria-valuetext", fmt(t));
  document.documentElement.style.setProperty("--threshold", byId("threshold").value + "%");
  presetButtons.forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.t === byId("threshold").value)),
  );
  if (personal) drawPersonal();
  else drawSamples();
}

function drawPersonal() {
  const n = photos.length;
  const probe = photos[n - 1];
  const verifying = operation === "verify";
  byId("verify").querySelector("span").textContent = verifying ? "Đang so khớp…" : "So khớp khuôn mặt";
  for (const id of ["verify", "choose", "cam", "capture"]) byId(id).disabled = !!operation;
  byId("verify").disabled = n < 4 || !!operation;
  byId("cam").querySelector("span").textContent = stream ? "Tắt camera" : "Bật camera";
  byId("choose").hidden = !!stream;
  byId("quickVerify").hidden = n < 4 || !!operation || !!verification;
  byId("capture").classList.toggle("primary", n < 4);
  byId("cam").classList.toggle("primary", !stream && n < 4);
  byId("capture").disabled = !!operation || !video.videoWidth;
  byId("capture").hidden = video.hidden = !stream;
  if (stream) {
    showViewer(
      "Camera",
      n + " / 6 ảnh",
      n < 3 ? poses[n] : n === 3 ? "Chụp ảnh kiểm tra" : "Đủ ảnh để so khớp",
      n < 3 ? "Đưa khuôn mặt vào giữa khung." : "Ảnh cuối dùng để kiểm tra.",
      null,
    );
  } else if (verifying) {
    showViewer(
      "Ảnh kiểm tra",
      "Đang xử lý",
      "Đang so khớp",
      "Đối chiếu với mẫu đăng ký…",
      probe,
      "neutral",
      true,
    );
  } else if (verification) {
    const matched = verification.score >= threshold();
    showViewer(
      "Ảnh kiểm tra",
      matched ? "Đạt ngưỡng" : "Dưới ngưỡng",
      matched ? "Khớp mẫu" : "Không khớp",
      comparison(verification.score) + " · " + fmt(verification.ms, 1) + " ms",
      probe,
      matched ? "good" : "bad",
    );
  } else {
    showViewer(
      n >= 4 ? "Ảnh kiểm tra" : "Ảnh đăng ký",
      n + " / 6 ảnh",
      n >= 4 ? "Sẵn sàng so khớp" : n === 3 ? "Thêm ảnh kiểm tra" : "Ảnh đăng ký " + n,
      n >= 4 ? "Ảnh cuối sẽ được dùng để kiểm tra." : "Cần ít nhất 3 ảnh đăng ký và 1 ảnh thử.",
      probe,
    );
  }
}

function stopCamera() {
  stream?.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;
  video.hidden = true;
}

function resetPrivate() {
  generation++;
  pendingRequest?.abort();
  pendingRequest = null;
  operation = "";
  stopCamera();
  photos = [];
  verification = null;
  byId("images").value = "";
  byId("consent").checked = false;
  byId("reply").textContent = "";
  photo.classList.remove("preview");
  updateTray();
}

function changeMode(next) {
  if (next === personal) return;
  personal = next;
  byId("personal").setAttribute("aria-pressed", String(next));
  byId("london").setAttribute("aria-pressed", String(!next));
  byId("sample").hidden = byId("run").hidden = next;
  byId("custom").hidden = !next;
  byId("viewer").classList.toggle("personal", next);
  byId("actions").hidden = byId("resetSession").hidden = !next;
  document.body.classList.toggle("samples", !next);
  resetPrivate();
  if (!next && !samples.length) run();
}

function allowed() {
  if (personal && byId("consent").checked && !permission.open) return true;
  byId("reply").textContent = "Cần xác nhận sự đồng ý trước khi dùng ảnh.";
  return false;
}

function updateTray() {
  const tray = byId("tray");
  tray.replaceChildren();
  const probeSlot = byId("probe");
  probeSlot.replaceChildren();
  const enrolled = photos.length >= 4 ? photos.length - 1 : photos.length;
  byId("count").textContent = enrolled < 3 ? enrolled + " / 3 ảnh" : enrolled + " ảnh";
  tray.style.setProperty("--slots", Math.max(3, enrolled));
  photos.forEach((src, i) => {
    const figure = document.createElement("figure");
    const caption = document.createElement("figcaption");
    const remove = document.createElement("button");
    const img = new Image();
    const probe = i === photos.length - 1 && i >= 3;
    caption.textContent = probe ? "Kiểm tra" : "Đăng ký " + (i + 1);
    img.src = src;
    img.alt = "";
    remove.textContent = "×";
    remove.setAttribute("aria-label", "Xóa ảnh " + caption.textContent);
    remove.disabled = !!operation;
    remove.onclick = () => {
      photos.splice(i, 1);
      verification = null;
      byId("reply").textContent = "";
      updateTray();
    };
    figure.append(img, remove, caption);
    (probe ? probeSlot : tray).append(figure);
  });
  for (let i = photos.length; i < 3; i++) {
    const slot = document.createElement("button");
    slot.className = "empty";
    slot.innerHTML =
      '<canvas width="140" height="140" data-pose="' +
      [0, -0.8, 0.8][i] +
      '"></canvas><span>' +
      poses[i] +
      "</span>";
    slot.onclick = () => requestInput("files");
    slot.disabled = !!operation;
    tray.append(slot);
  }
  if (photos.length < 4) {
    const placeholder = document.createElement("button");
    placeholder.disabled = photos.length < 3 || !!operation;
    placeholder.innerHTML =
      '<svg><use href="#scan"/></svg>' +
      (photos.length < 3 ? "Thêm ảnh kiểm tra sau khi đăng ký" : "Chọn ảnh kiểm tra");
    placeholder.onclick = () => requestInput("files");
    probeSlot.append(placeholder);
  } else {
    const note = document.createElement("span");
    note.textContent = "Ảnh cuối sẽ được đối chiếu với " + enrolled + " ảnh đăng ký.";
    probeSlot.append(note);
  }
  draw();
}

function addImage(source) {
  if (!allowed()) return;
  const w = source.videoWidth || source.width;
  const h = source.videoHeight || source.height;
  if (!w || !h) {
    byId("reply").textContent = "Chưa có khung hình. Hãy thử lại.";
    return;
  }
  if (photos.length >= 6) {
    byId("reply").textContent = "Tối đa 6 ảnh. Hãy xóa một ảnh trước khi thêm.";
    return;
  }
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, 960 / Math.max(w, h));
  canvas.width = Math.max(1, Math.round(w * scale));
  canvas.height = Math.max(1, Math.round(h * scale));
  canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
  photos.push(canvas.toDataURL("image/jpeg", 0.91));
  verification = null;
  byId("reply").textContent = "";
  if (photos.length === 6) stopCamera();
}

async function camera() {
  if (stream) {
    stopCamera();
    draw();
    return;
  }
  if (!allowed() || operation) return;
  const ticket = generation;
  verification = null;
  operation = "camera";
  byId("reply").textContent = "";
  updateTray();
  try {
    const media = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
    if (ticket !== generation) {
      media.getTracks().forEach((track) => track.stop());
      return;
    }
    stream = media;
    video.srcObject = media;
    revealViewer();
    media.getVideoTracks()[0].onended = () => {
      if (stream === media) {
        stopCamera();
        draw();
      }
    };
  } catch {
    if (ticket === generation)
      byId("reply").textContent = "Không mở được camera. Bạn có thể chọn ảnh từ máy.";
  } finally {
    if (ticket === generation) {
      operation = "";
      updateTray();
    }
  }
}

async function loadImages() {
  const files = Array.from(byId("images").files);
  byId("images").value = "";
  if (!allowed() || operation || !files.length) return;
  if (files.length + photos.length > 6) {
    byId("reply").textContent = "Tối đa 6 ảnh. Vui lòng chọn ít tệp hơn.";
    return;
  }
  stopCamera();
  const ticket = generation;
  operation = "read";
  updateTray();
  try {
    for (const file of files) {
      const bitmap = await createImageBitmap(file);
      try {
        if (generation !== ticket) return;
        addImage(bitmap);
      } finally {
        bitmap.close();
      }
    }
  } catch {
    if (ticket === generation)
      byId("reply").textContent = "Không đọc được ảnh. Hãy dùng JPEG, PNG hoặc WebP.";
  } finally {
    if (ticket === generation) {
      operation = "";
      updateTray();
    }
  }
}

const messages = {
  duplicate: "Ảnh đăng ký trùng nhau. Hãy thay bằng góc chụp khác.",
  same_probe: "Cần ảnh kiểm tra khác ảnh đăng ký.",
  multiple_faces: "Phát hiện nhiều khuôn mặt. Chỉ để một người trong khung.",
  no_face: "Không thấy mặt trong ít nhất một ảnh.",
  small_face: "Khuôn mặt quá nhỏ. Hãy chụp gần hơn.",
  inconsistent: "Các ảnh đăng ký quá khác nhau. Kiểm tra lại mẫu.",
  size: "Ảnh quá lớn. Hãy giảm kích thước ảnh.",
  bad_image: "Không đọc được ảnh.",
};

async function verify() {
  if (!allowed() || operation) return;
  if (photos.length < 4) {
    byId("reply").textContent = "Cần ít nhất 4 ảnh.";
    return;
  }
  stopCamera();
  const ticket = generation;
  operation = "verify";
  verification = null;
  byId("reply").textContent = "";
  pendingRequest = new AbortController();
  updateTray();
  revealViewer();
  try {
    const response = await fetch("/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: pendingRequest.signal,
      body: JSON.stringify({ images: photos.map((src) => src.split(",")[1]), consent: true }),
    });
    const result = await response.json();
    if (ticket !== generation) return;
    if (response.ok) verification = result;
    else byId("reply").textContent = messages[result.detail] || "Hãy kiểm tra lại ảnh đã chọn.";
  } catch {
    if (ticket === generation) byId("reply").textContent = "Không kết nối được máy chủ.";
  } finally {
    if (ticket === generation) {
      operation = "";
      pendingRequest = null;
      updateTray();
      if (verification) highlight();
      else byId("reply").scrollIntoView({ block: "nearest" });
    }
  }
}

byId("threshold").oninput = draw;
presetButtons.forEach((button) => {
  button.onclick = () => {
    byId("threshold").value = button.dataset.t;
    draw();
  };
});
byId("run").onclick = run;
byId("personal").onclick = () => changeMode(true);
byId("london").onclick = () => changeMode(false);
byId("resetSession").onclick = () => {
  byId("threshold").value = "60";
  resetPrivate();
};
const poses = ["Chính diện", "Nghiêng trái", "Nghiêng phải"];
const permission = byId("permission");
let requestedInput;
function requestInput(type) {
  if (operation || !personal || permission.open) return;
  if (!byId("consent").checked) {
    requestedInput = type;
    byId("continue").disabled = true;
    permission.showModal();
    return;
  }
  if (type === "camera") camera();
  else byId("images").click();
}
byId("consent").onchange = () => {
  byId("continue").disabled = !byId("consent").checked;
};
permission.oncancel = byId("cancel").onclick = () => {
  byId("consent").checked = false;
  permission.close();
};
byId("continue").onclick = () => {
  permission.close();
  requestInput(requestedInput);
};
byId("help").onclick = () => byId("guide").showModal();
function toggleViewer() {
  const big = document.body.classList.toggle("expanded");
  for (const node of document.querySelectorAll("header, .intro, aside, footer")) node.inert = big;
  const name = big ? "Thu nhỏ khung quét" : "Phóng to khung quét";
  byId("full").setAttribute("aria-label", name);
  byId("full").title = name;
}
byId("full").onclick = toggleViewer;
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && document.body.classList.contains("expanded") && !permission.open)
    toggleViewer();
});
byId("choose").onclick = () => requestInput("files");
byId("images").onchange = loadImages;
byId("cam").onclick = () => requestInput("camera");
byId("capture").onclick = () => {
  if (stream) {
    addImage(video);
    updateTray();
    if (photos.length === 6) revealViewer();
  }
};
video.onloadedmetadata = () => {
  if (stream) drawPersonal();
};
byId("quickVerify").onclick = byId("verify").onclick = verify;
window.addEventListener("pagehide", resetPrivate);
changeMode(true);
