import { api, buildImageFormData } from "../shared/api/http";
import type { AuthUser, SignUpPayload, LoginPayload } from "./types";

export async function signUp(payload: SignUpPayload): Promise<AuthUser> {
  const res = await api.post("/auth/signup", payload);
  return res.data;
}

export async function logIn(payload: LoginPayload): Promise<AuthUser> {
  const res = await api.post("/auth/login", payload);
  return res.data;
}

export async function logOut(): Promise<{ ok: boolean }> {
  const res = await api.post("/auth/logout");
  return res.data;
}

export async function getAuthMe(): Promise<AuthUser | null> {
  const res = await api.get("/auth/me");
  return res.data.user;
}

export async function uploadProfileImage(file: File): Promise<{ imageUrl: string; user: AuthUser }> {
  const res = await api.post("/users/me/profile-image", buildImageFormData(file));
  return res.data;
}
