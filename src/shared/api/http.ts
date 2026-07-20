import axios from "axios";

export const api = axios.create({
  baseURL: "/api",
  timeout: 8000,
});

export function buildImageFormData(file: File): FormData {
  const formData = new FormData();
  formData.append("image", file);
  return formData;
}
