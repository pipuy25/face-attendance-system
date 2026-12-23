import { useCallback, useEffect, useState } from "react";

/** Tải dữ liệu, giữ lỗi để hiện lên màn hình, có hàm tải lại. */
export function useLoad(load) {
  const [state, setState] = useState({ data: null, error: null });
  const reload = useCallback(
    () =>
      load().then(
        (data) => setState({ data, error: null }),
        (error) => setState({ data: null, error: error.message }),
      ),
    [load],
  );
  useEffect(() => {
    reload();
  }, [reload]);
  return { ...state, reload };
}
