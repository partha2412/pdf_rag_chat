
const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8001";

export const uploadPDF = async (file: File) => {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_URL}/api/v1/ingest`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    throw new Error("PDF upload failed");
  }

  return response.json();
};

// ✅ OPTION A: Standard FastAPI JSON Body (Most Common)
// export const askQuestion = async (query: string, top_k = 10) => {
//   const response = await fetch(`${API_URL}/api/v1/ask`, {
//     method: "POST",
//     headers: {
//       "Content-Type": "application/json",
//     },
//     body: JSON.stringify({ query, top_k }),
//   });

//   if (!response.ok) {
//     const errorData = await response.json().catch(() => ({}));
//     throw new Error(errorData.detail || `Server error: ${response.status}`);
//   }

//   return response.json();
// };

// ✅ OPTION B: Keep this ONLY if your FastAPI route defines query params:
// async def ask(query: str, top_k: int = 5)
export const askQuestion = async (query: string, top_k = 5) => {
  const params = new URLSearchParams({ query, top_k: String(top_k) });
  const response = await fetch(`${API_URL}/api/v1/ask?${params}`, {
    method: "POST",
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || `Server error: ${response.status}`);
  }

  return response.json();
};

