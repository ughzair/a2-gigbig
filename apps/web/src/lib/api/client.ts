// Thin wrapper around the types generated from FastAPI's OpenAPI schema (schema.d.ts).
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export const token = () => localStorage.getItem("token") ?? "";

export const api = createClient<paths>({ baseUrl: "" });
api.use({
  onRequest({ request }) {
    if (token()) request.headers.set("Authorization", `Bearer ${token()}`);
    return request;
  },
  onResponse({ response }) {
    if (response.status === 401 && token()) {
      localStorage.removeItem("token");
      location.assign("/");
    }
    return response;
  },
});

export async function unwrap<T>(call: Promise<{ data?: T; error?: unknown }>): Promise<T> {
  const { data, error } = await call;
  if (error !== undefined || data === undefined) {
    const detail = (error as { detail?: unknown })?.detail;
    throw new Error(typeof detail === "string" ? detail : "Something went wrong.");
  }
  return data;
}
