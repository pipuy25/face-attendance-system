import { ApiError } from "./mock.js";

export function createHttpApi(baseUrl, getAdminKey) {
  async function call(path, { method = "GET", json, form, query, admin = true } = {}) {
    const url = new URL(`/api/v1${path}`, baseUrl);
    for (const [key, value] of Object.entries(query ?? {})) {
      if (value !== undefined && value !== "" && value !== null) url.searchParams.set(key, value);
    }
    const headers = {};
    if (admin) headers["X-Admin-Key"] = getAdminKey();
    if (json) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(url, { method, headers, body: form ?? (json && JSON.stringify(json)) });
    } catch {
      throw new ApiError(0, `Không kết nối được máy chủ ${baseUrl}`);
    }
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      const detail = typeof data?.detail === "string" ? data.detail : `Máy chủ trả lỗi ${response.status}`;
      throw new ApiError(response.status, detail);
    }
    return data;
  }

  return {
    check({ action, image }) {
      const form = new FormData();
      form.set("action", action);
      form.set("image", image, "frame.jpg");
      return call("/attendance/check", { method: "POST", form, admin: false });
    },
    listEmployees: () => call("/employees"),
    createEmployee: (body) => call("/employees", { method: "POST", json: { ...body, department: body.department || null } }),
    updateEmployee: (id, patch) => call(`/employees/${id}`, { method: "PATCH", json: patch }),
    enrollFace(id, images) {
      const form = new FormData();
      images.forEach((image, i) => form.append("images", image, `face-${i + 1}.jpg`));
      return call(`/employees/${id}/face`, { method: "POST", form });
    },
    history: (query) => call("/attendance/history", { query }),
    listLogs: (query) => call("/recognition-logs", { query }),
    review: (id, body) => call(`/recognition-logs/${id}/review`, { method: "POST", json: body }),
    stats: () => call("/stats/recognition"),
  };
}
