import { api, buildImageFormData } from "../shared/api/http";
import type { Club, CreateClubPayload, ClubMembership, ClubDetailPayload } from "./types";

export async function getClubs(): Promise<Club[]> {
  const res = await api.get("/clubs");
  return res.data;
}

export async function getClubDetail(clubId: string): Promise<ClubDetailPayload> {
  const res = await api.get(`/clubs/${encodeURIComponent(clubId)}/detail`);
  return res.data;
}

export async function createClub(payload: CreateClubPayload): Promise<Club> {
  const res = await api.post("/clubs", payload);
  return res.data;
}

export async function uploadClubImage(clubId: string, file: File): Promise<{ imageUrl: string; club: Club }> {
  const res = await api.post(`/clubs/${encodeURIComponent(clubId)}/image`, buildImageFormData(file));
  return res.data;
}

export async function updateClubDetails(clubId: string, payload: CreateClubPayload): Promise<Club> {
  const res = await api.put(`/clubs/${encodeURIComponent(clubId)}`, payload);
  return res.data;
}

export async function setClubFavorite(clubId: string, favorite: boolean, userId = "u1"): Promise<{
  clubId: string;
  favorite: boolean;
  favoriteClubIds: string[];
}> {
  const res = await api.put(`/clubs/${encodeURIComponent(clubId)}/favorite`, { userId, favorite });
  return res.data;
}

export async function followClub(clubId: string): Promise<{
  clubId: string;
  following: boolean;
  favoriteClubIds: string[];
}> {
  const res = await api.post(`/clubs/${encodeURIComponent(clubId)}/follow`);
  return res.data;
}

export async function unfollowClub(clubId: string): Promise<{
  clubId: string;
  following: boolean;
  favoriteClubIds: string[];
}> {
  const res = await api.delete(`/clubs/${encodeURIComponent(clubId)}/follow`);
  return res.data;
}

export async function getMyFollowedClubs(): Promise<Club[]> {
  const res = await api.get("/users/me/followed-clubs");
  return res.data;
}

export async function getManagedClubs(): Promise<Club[]> {
  const res = await api.get("/users/me/managed-clubs");
  return res.data;
}

export async function getClubMemberships(clubId: string): Promise<ClubMembership[]> {
  const res = await api.get(`/clubs/${encodeURIComponent(clubId)}/memberships`);
  return res.data;
}
