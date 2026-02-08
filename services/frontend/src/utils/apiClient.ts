const baseURL = typeof window !== "undefined" ? "" : (process.env.API_GATEWAY_URL || "http://localhost:8080");

export const apiClient = {
  async get<T>(endpoint: string): Promise<T> {
    const url = baseURL ? `${baseURL}${endpoint}` : endpoint;
    const res = await fetch(url, { keepalive: true });
    if (!res.ok) throw new Error(`API Error: ${res.statusText}`);
    return res.json() as Promise<T>;
  },
  async post<T>(endpoint: string, data: unknown): Promise<T> {
    const url = baseURL ? `${baseURL}${endpoint}` : endpoint;
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
      keepalive: true,
    });
    if (!res.ok) throw new Error(`API Error: ${res.statusText}`);
    return res.json() as Promise<T>;
  },
};
