import { api } from "../shared/api/http";
import type { AuthUser, UserResponse, OnboardingPayload, PrivacySettings } from "./types";

export async function getUser(): Promise<UserResponse> {
  const res = await api.get("/profile");
  return res.data;
}

export async function getInterests(): Promise<string[]> {
  const res = await api.get("/interests");
  return res.data.interests;
}

export async function getMyInterests(): Promise<string[]> {
  const res = await api.get("/users/me/interests");
  return res.data.interests;
}

export async function saveMyInterests(interests: string[]): Promise<{
  interests: string[];
  user: AuthUser;
}> {
  const res = await api.post("/users/me/interests", { interests });
  return res.data;
}

export async function getMyPrivacySettings(): Promise<PrivacySettings> {
  const res = await api.get("/users/me/privacy-settings");
  return res.data.settings;
}

export async function updateMyPrivacySettings(payload: Omit<PrivacySettings, "id" | "userId" | "createdAt" | "updatedAt">): Promise<PrivacySettings> {
  const res = await api.put("/users/me/privacy-settings", payload);
  return res.data.settings;
}

export async function completeOnboarding(payload: OnboardingPayload): Promise<{
  ok: boolean;
  interests: string[];
  starterClubIds: string[];
  starterFriendIds: string[];
  user: AuthUser;
}> {
  const res = await api.post("/users/me/onboarding", payload);
  return res.data;
}
