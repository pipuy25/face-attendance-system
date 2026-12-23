const zone = "Asia/Ho_Chi_Minh";

/** Ngày công (YYYY-MM-DD) theo giờ Việt Nam. */
export const workDate = (date = new Date()) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: zone }).format(date);

export const clock = (value) =>
  value
    ? new Intl.DateTimeFormat("vi-VN", { timeZone: zone, hour: "2-digit", minute: "2-digit" }).format(new Date(value))
    : "--:--";

export const dayLabel = (value) =>
  new Intl.DateTimeFormat("vi-VN", { timeZone: zone, weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date(value));
