// Trùng với MESSAGES trong backend/app/service.py.
export const MESSAGES = {
  ok: "Chấm công thành công",
  no_face: "Không thấy khuôn mặt, hãy đứng gần camera hơn",
  multiple_faces: "Có nhiều khuôn mặt, hãy đứng từng người một",
  unknown: "Không nhận ra, hãy thử lại hoặc liên hệ quản trị",
  employee_inactive: "Nhân viên không còn hoạt động",
  already_checked_in: "Hôm nay bạn đã chấm công vào rồi",
  not_checked_in: "Hôm nay bạn chưa chấm công vào",
  already_checked_out: "Hôm nay bạn đã chấm công ra rồi",
};

export const OUTCOMES = {
  matched: "Nhận ra",
  unknown: "Không nhận ra",
  no_face: "Không thấy mặt",
  multiple_faces: "Nhiều mặt",
};
