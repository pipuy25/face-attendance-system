import { createHttpApi } from "./http.js";
import { createMockApi } from "./mock.js";

const baseUrl = import.meta.env.VITE_API_URL;

export const isMock = !baseUrl;
export const getAdminKey = () => sessionStorage.getItem("adminKey") ?? "";
export const setAdminKey = (key) => sessionStorage.setItem("adminKey", key);
export const api = isMock ? createMockApi() : createHttpApi(baseUrl, getAdminKey);
