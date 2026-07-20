export type Building = {
  id: string;
  name: string;
  mapPosition?: { x: number; y: number };
  /** WGS84 coordinates for interactive campus map / Mapillary. */
  lat?: number;
  lng?: number;
  floors: number[];
  todayEventsCount?: number;
};

export type Club = {
  id: string;
  name: string;
  category: string;
  description: string;
  favorite: boolean;
  meetingLocation?: string;
  contactEmail?: string;
  socialLink?: string;
  imageUrl?: string;
  followerCount?: number;
  becauseYouLike?: string | null;
  userRole?: "owner" | "admin" | "member" | null;
  canManageEvents?: boolean;
  canEditClub?: boolean;
  activeEventCount?: number;
};

export type CreateClubPayload = {
  name: string;
  category: string;
  description: string;
  meetingLocation: string;
  contactEmail: string;
  socialLink: string;
  imageUrl: string;
};

export type ApiErrorPayload = {
  error?: string;
  details?: string;
  fieldErrors?: Record<string, string>;
};

export type EventPayload = {
  title: string;
  description: string;
  building: string;
  floor: number | "";
  room: string;
  startTime: string;
  endTime: string;
  capacity: number | "";
  foodAvailable: boolean;
  foodType: string;
  tags: string[];
  imageUrl: string;
};

export type ClubMembership = {
  id: string;
  userId: string;
  clubId: string;
  role: "owner" | "admin" | "member";
  createdAt: string;
  name: string;
  email?: string | null;
  program?: string | null;
  year?: string | null;
};

export type AuthFieldErrors = Partial<Record<"fullName" | "email" | "password" | "confirmPassword" | "program" | "year", string>>;

export type AuthUser = {
  id: string;
  name: string;
  email?: string | null;
  program?: string | null;
  year?: string | null;
  profileImageUrl?: string | null;
  onboardingCompleted: boolean;
  interests: string[];
  favoriteClubIds: string[];
  attendingEventIds: string[];
};

export type SignUpPayload = {
  fullName: string;
  email: string;
  password: string;
  confirmPassword: string;
  program: string;
  year: string;
};

export type LoginPayload = {
  email: string;
  password: string;
};

export type Friend = {
  id: string;
  name: string;
  email?: string | null;
  program?: string | null;
  year?: string | null;
  avatarColor?: string;
  profileImageUrl?: string | null;
  attendingEventIds: string[];
  sharedClubCount: number;
  mutualFriendsCount: number;
  canReceiveFriendRequests?: boolean;
  canReceiveMessages?: boolean;
  canReceiveEventInvites?: boolean;
  isProfileRestricted?: boolean;
  privacyNote?: string | null;
};

export type FriendSearchResult = Friend & {
  status: "none" | "friends" | "requested" | "incoming_request";
  requestId?: string | null;
};

export type FriendRequest = {
  id: string;
  senderUserId: string;
  receiverUserId: string;
  status: "pending" | "accepted" | "declined";
  createdAt: string;
  direction: "incoming" | "outgoing";
  user: Friend | null;
};

export type SocialUser = {
  id: string;
  name: string;
  email?: string | null;
  program?: string | null;
  year?: string | null;
  avatarColor?: string | null;
  profileImageUrl?: string | null;
};

export type EventInvite = {
  id: string;
  eventId: string;
  senderUserId: string;
  recipientUserId: string;
  status: "pending" | "accepted" | "declined";
  message: string;
  createdAt: string;
  respondedAt?: string | null;
  event: {
    id: string;
    title: string;
    clubId: string;
    clubName: string;
    building: string;
    room: string;
    startTime: string;
    endTime: string;
    status: "active" | "cancelled";
  };
  sender: SocialUser | null;
  recipient: SocialUser | null;
};

export type EventInviteSummary = {
  eventId: string;
  incoming: EventInvite[];
  outgoing: EventInvite[];
  accepted: EventInvite[];
  invitableFriends: SocialUser[];
};

export type UserEventInvitesResponse = {
  incoming: EventInvite[];
  outgoing: EventInvite[];
  history: EventInvite[];
};

export type ConversationSummary = {
  id: string;
  createdAt: string;
  updatedAt: string;
  otherParticipant: SocialUser | null;
  lastMessagePreview: string;
  lastMessageTime?: string | null;
  unreadCount: number;
  canSendMessages?: boolean;
  messageRestriction?: string | null;
};

export type ChatMessage = {
  id: string;
  conversationId: string;
  senderUserId: string;
  body: string;
  createdAt: string;
  isRead: boolean;
  sender: SocialUser | null;
};

export type FriendsEventsFeedItem = {
  eventId: string;
  title: string;
  clubId: string;
  clubName: string;
  building: string;
  floor: number;
  room: string;
  startTime: string;
  endTime: string;
  friendCount: number;
  friends: Friend[];
};

export type EventFriendsGoingResponse = {
  eventId: string;
  count: number;
  currentUserGoing: boolean;
  friends: Friend[];
};

export type EventModel = {
  id: string;
  title: string;
  clubId: string;
  createdByUserId?: string | null;
  building: string;
  floor: number;
  room: string;
  startTime: string; // ISO
  endTime: string; // ISO
  attendanceCount: number;
  capacity: number;
  foodAvailable: boolean;
  foodType?: string | null;
  description: string;
  imageUrl?: string;
  status?: "active" | "cancelled";
  isCancelled?: boolean;
  tags: string[];
  friendsGoing: string[];
  friendCount?: number;
  happeningNow?: boolean;
  canManage?: boolean;
};

export type ActivityFeedItem = {
  id: string;
  kind: "event_join" | "club_follow";
  actorName: string;
  text: string;
  time: string;
  payload: Record<string, string>;
};

export type DiscoveryNotification = {
  id: string;
  kind: "event_recommendation" | "friend_activity";
  title: string;
  subtitle: string;
  time: string;
};

export type NotificationItem = {
  id: string;
  type: string;
  title: string;
  message: string;
  isRead: boolean;
  isDismissed: boolean;
  createdAt: string;
  actorUserId?: string | null;
  eventId?: string | null;
  clubId?: string | null;
  link?: string | null;
};

export type DiscoveryPayload = {
  forYouEvents: EventModel[];
  trendingEvents: EventModel[];
  recommendedClubs: Club[];
  suggestedFriends: FriendSearchResult[];
  activityFeed: ActivityFeedItem[];
  notifications: DiscoveryNotification[];
  interests: string[];
  selectedInterests: string[];
};

export type SearchResultUser = FriendSearchResult;

export type SearchResultEvent = EventModel & {
  clubName: string;
  buildingName: string;
};

export type SearchResponse = {
  clubs: Club[];
  events: SearchResultEvent[];
  users: SearchResultUser[];
  buildings: Building[];
};

export type ClubDetailPayload = {
  club: Club;
  upcomingEvents: EventModel[];
  tags: string[];
  relatedClubs: Club[];
  friendFollowerCount: number;
  memberships: ClubMembership[];
};

export type ScheduleClass = {
  id: string;
  title: string;
  dayOfWeek: string;
  startTime: string; // HH:MM
  endTime: string; // HH:MM
  startDateTime: string; // ISO
  endDateTime: string; // ISO
  location: string;
};

export type ScheduleResponse = {
  weekStart: string; // YYYY-MM-DD
  classes: ScheduleClass[];
};

export type UserResponse = {
  id: string;
  name: string;
  program: string;
  email?: string | null;
  year?: string | null;
  profileImageUrl?: string | null;
  onboardingCompleted: boolean;
  interests: string[];
  favoriteClubIds: string[];
  attendingEventIds: string[];
};

export type OnboardingPayload = {
  interests: string[];
  starterClubIds: string[];
  starterFriendIds: string[];
};

export type PrivacyVisibility = "public" | "friends" | "private";
export type PrivacyAudience = "everyone" | "mutuals_only" | "nobody";
export type PrivacyMessageAudience = "friends" | "nobody";

export type PrivacySettings = {
  id: string;
  userId: string;
  profileVisibility: PrivacyVisibility;
  clubsVisibility: PrivacyVisibility;
  attendanceVisibility: PrivacyVisibility;
  activityVisibility: PrivacyVisibility;
  allowFriendRequestsFrom: PrivacyAudience;
  allowMessagesFrom: PrivacyMessageAudience;
  allowEventInvitesFrom: PrivacyMessageAudience;
  showInSearch: boolean;
  createdAt: string;
  updatedAt: string;
};
