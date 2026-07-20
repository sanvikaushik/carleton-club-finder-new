import { api } from "../shared/api/http";
import type { Friend, FriendSearchResult, FriendRequest, EventInvite, EventInviteSummary, UserEventInvitesResponse, ConversationSummary, ChatMessage, FriendsEventsFeedItem, EventFriendsGoingResponse } from "./types";

export async function getFriends(): Promise<Friend[]> {
  const res = await api.get("/friends");
  return res.data;
}

export async function searchUsers(query: string): Promise<FriendSearchResult[]> {
  const res = await api.get("/users/search", { params: { q: query } });
  return res.data;
}

export async function getFriendRequests(): Promise<{
  incoming: FriendRequest[];
  outgoing: FriendRequest[];
}> {
  const res = await api.get("/friends/requests");
  return res.data;
}

export async function sendFriendRequest(receiverUserId: string): Promise<FriendRequest> {
  const res = await api.post("/friends/request", { receiverUserId });
  return {
    ...res.data,
    createdAt: res.data.createdAt ?? new Date().toISOString(),
    direction: "outgoing",
  };
}

export async function acceptFriendRequest(requestId: string): Promise<{
  id: string;
  status: "accepted";
  user: Friend | null;
}> {
  const res = await api.post(`/friends/request/${encodeURIComponent(requestId)}/accept`);
  return res.data;
}

export async function declineFriendRequest(requestId: string): Promise<{
  id: string;
  status: "declined";
}> {
  const res = await api.post(`/friends/request/${encodeURIComponent(requestId)}/decline`);
  return res.data;
}

export async function removeFriend(friendId: string): Promise<{
  friendId: string;
  removed: boolean;
}> {
  const res = await api.delete(`/friends/${encodeURIComponent(friendId)}`);
  return res.data;
}

export async function getEventFriendsGoing(eventId: string): Promise<EventFriendsGoingResponse> {
  const res = await api.get(`/events/${encodeURIComponent(eventId)}/friends-going`);
  return res.data;
}

export async function getMyFriendsEvents(): Promise<FriendsEventsFeedItem[]> {
  const res = await api.get("/users/me/friends-events");
  return res.data;
}

export async function getEventInvites(eventId: string): Promise<EventInviteSummary> {
  const res = await api.get(`/events/${encodeURIComponent(eventId)}/invites`);
  return res.data;
}

export async function sendEventInvite(eventId: string, recipientUserId: string, message: string): Promise<EventInvite> {
  const res = await api.post(`/events/${encodeURIComponent(eventId)}/invites`, { recipientUserId, message });
  return res.data.invite;
}

export async function getMyEventInvites(): Promise<UserEventInvitesResponse> {
  const res = await api.get("/users/me/event-invites");
  return res.data;
}

export async function acceptEventInvite(inviteId: string): Promise<{
  invite: EventInvite;
  attendanceCount: number;
  attendingEventIds: string[];
}> {
  const res = await api.post(`/event-invites/${encodeURIComponent(inviteId)}/accept`);
  return res.data;
}

export async function declineEventInvite(inviteId: string): Promise<{
  invite: EventInvite;
}> {
  const res = await api.post(`/event-invites/${encodeURIComponent(inviteId)}/decline`);
  return res.data;
}

export async function getConversations(): Promise<ConversationSummary[]> {
  const res = await api.get("/conversations");
  return res.data;
}

export async function createConversation(friendUserId: string): Promise<ConversationSummary> {
  const res = await api.post("/conversations", { friendUserId });
  return res.data;
}

export async function getConversation(conversationId: string): Promise<ConversationSummary> {
  const res = await api.get(`/conversations/${encodeURIComponent(conversationId)}`);
  return res.data;
}

export async function getConversationMessages(conversationId: string): Promise<ChatMessage[]> {
  const res = await api.get(`/conversations/${encodeURIComponent(conversationId)}/messages`);
  return res.data;
}

export async function sendConversationMessage(conversationId: string, body: string): Promise<ChatMessage> {
  const res = await api.post(`/conversations/${encodeURIComponent(conversationId)}/messages`, { body });
  return res.data.message;
}

export async function markConversationRead(conversationId: string): Promise<{ updatedCount: number }> {
  const res = await api.post(`/conversations/${encodeURIComponent(conversationId)}/read`);
  return res.data;
}
