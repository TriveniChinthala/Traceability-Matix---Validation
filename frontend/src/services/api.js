import axios from "axios";

const API_BASE_URL = "http://127.0.0.1:8000";

const api = axios.create({
  baseURL: API_BASE_URL,
});

export async function uploadDocument(file, expectedType = "") {
  const formData = new FormData();
  formData.append("file", file);
  if (expectedType) {
    formData.append("expected_type", expectedType);
  }

  const response = await api.post("/upload", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });

  return response.data;
}

export async function deleteDocument(filename) {
  const response = await api.delete(`/upload/${encodeURIComponent(filename)}`);
  return response.data;
}

export async function getUploadedDocuments() {
  const response = await api.get("/uploads");
  return response.data;
}

export async function deleteAllDocuments() {
  const response = await api.delete("/uploads");
  return response.data;
}

export async function generateRtm() {
  const response = await api.get("/generate-matrix", {
    responseType: "blob",
  });

  return response.data;
}

export async function getMappingResults() {
  const response = await api.get("/map");
  return response.data;
}

export async function getDocumentPreviewData(filename) {
  const response = await api.get(`/uploads/preview-data/${encodeURIComponent(filename)}`);
  return response.data;
}

export function getDocumentPreviewUrl(filename) {
  return `${API_BASE_URL}/uploads/preview/${encodeURIComponent(filename)}`;
}

export default api;
