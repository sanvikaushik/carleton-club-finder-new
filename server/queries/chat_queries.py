from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
    from .friend_queries import are_friends
    from .privacy_queries import build_privacy_context, can_send_message_context
except ImportError:
    from db import get_collection
    from queries.friend_queries import are_friends
    from queries.privacy_queries import build_privacy_context, can_send_message_context


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _message_block_message(context: dict) -> str:
    if context["settings"]["allowMessagesFrom"] == "nobody":
        return "This user is not accepting messages."
    return "You can only message friends."


def _serialize_user_doc(user: dict | None) -> dict[str, str | None]:
    if user is None:
        return {
            "id": None,
            "name": None,
            "email": None,
            "program": None,
            "year": None,
            "avatarColor": None,
            "profileImageUrl": None,
        }
    return {
        "id": user.get("id"),
        "name": user.get("name"),
        "email": user.get("email"),
        "program": user.get("program"),
        "year": user.get("year"),
        "avatarColor": user.get("avatarColor") or user.get("avatar_color"),
        "profileImageUrl": user.get("profileImageUrl") or user.get("profile_image_url"),
    }


def _serialize_message_doc(message: dict, sender: dict | None) -> dict:
    return {
        "id": message["id"],
        "conversation_id": message.get("conversationId") or message.get("conversation_id"),
        "sender_user_id": message.get("senderUserId") or message.get("sender_user_id"),
        "body": message.get("body"),
        "created_at": message.get("createdAt") or message.get("created_at"),
        "is_read": bool(message.get("isRead", message.get("is_read", False))),
        "sender": _serialize_user_doc(sender),
    }


def _serialize_conversation(
    conversation: dict,
    other_user: dict | None,
    *,
    last_message_preview: str = "",
    last_message_time: str | None = None,
    unread_count: int = 0,
    can_send_messages: bool = True,
    message_restriction: str | None = None,
) -> dict:
    return {
        "id": conversation["id"],
        "created_at": conversation.get("createdAt") or conversation.get("created_at"),
        "updated_at": conversation.get("updatedAt") or conversation.get("updated_at"),
        "other_participant": _serialize_user_doc(other_user),
        "last_message_preview": last_message_preview or "",
        "last_message_time": last_message_time
        or conversation.get("updatedAt")
        or conversation.get("updated_at"),
        "unread_count": int(unread_count or 0),
        "can_send_messages": can_send_messages,
        "message_restriction": message_restriction,
    }


def _get_direct_conversation_id(user_id: str, other_user_id: str) -> str | None:
    row = get_collection("conversations").find_one(
        {
            "participantIds": {"$all": [user_id, other_user_id], "$size": 2},
        }
    )
    return row["id"] if row is not None else None


def _conversation_permissions(user_id: str, other_user_id: str) -> tuple[bool, str | None]:
    context = build_privacy_context(None, user_id, other_user_id)
    can_send = can_send_message_context(context) and are_friends(user_id, other_user_id)
    return can_send, None if can_send else _message_block_message(context)


def _other_participant_id(conversation: dict, user_id: str) -> str | None:
    participants = conversation.get("participantIds") or conversation.get("participant_ids") or []
    for participant_id in participants:
        if participant_id != user_id:
            return participant_id
    return None


def _last_message_for_conversation(conversation_id: str) -> dict | None:
    return get_collection("messages").find_one(
        {"conversationId": conversation_id},
        sort=[("createdAt", -1), ("id", -1)],
    )


def _unread_count_for_conversation(conversation_id: str, user_id: str) -> int:
    return int(
        get_collection("messages").count_documents(
            {
                "conversationId": conversation_id,
                "senderUserId": {"$ne": user_id},
                "isRead": False,
            }
        )
    )


def _get_conversation_row_for_user(user_id: str, conversation_id: str) -> dict | None:
    conversation = get_collection("conversations").find_one(
        {"id": conversation_id, "participantIds": user_id}
    )
    if conversation is None:
        return None

    other_id = _other_participant_id(conversation, user_id)
    other_user = get_collection("users").find_one({"id": other_id}) if other_id else None
    last_message = _last_message_for_conversation(conversation_id)
    can_send, message_restriction = _conversation_permissions(user_id, other_id or "")
    return _serialize_conversation(
        conversation,
        other_user,
        last_message_preview=(last_message or {}).get("body") or "",
        last_message_time=(last_message or {}).get("createdAt")
        or (last_message or {}).get("created_at"),
        unread_count=_unread_count_for_conversation(conversation_id, user_id),
        can_send_messages=can_send,
        message_restriction=message_restriction,
    )


def list_conversations_for_user(user_id: str) -> list[dict]:
    conversations = list(get_collection("conversations").find({"participantIds": user_id}))
    serialized = []
    for conversation in conversations:
        other_id = _other_participant_id(conversation, user_id)
        other_user = get_collection("users").find_one({"id": other_id}) if other_id else None
        last_message = _last_message_for_conversation(conversation["id"])
        can_send, message_restriction = _conversation_permissions(user_id, other_id or "")
        serialized.append(
            _serialize_conversation(
                conversation,
                other_user,
                last_message_preview=(last_message or {}).get("body") or "",
                last_message_time=(last_message or {}).get("createdAt")
                or (last_message or {}).get("created_at"),
                unread_count=_unread_count_for_conversation(conversation["id"], user_id),
                can_send_messages=can_send,
                message_restriction=message_restriction,
            )
        )

    serialized.sort(
        key=lambda item: (item.get("last_message_time") or item.get("updated_at") or "", item.get("id") or ""),
        reverse=True,
    )
    return serialized


def create_or_get_direct_conversation(user_id: str, other_user_id: str) -> dict:
    if user_id == other_user_id:
        raise ValueError("You cannot start a conversation with yourself.")
    if not are_friends(user_id, other_user_id):
        raise PermissionError("You can only message friends.")

    if get_collection("users").find_one({"id": other_user_id}) is None:
        raise LookupError("Student not found.")

    privacy_context = build_privacy_context(None, user_id, other_user_id)
    if not can_send_message_context(privacy_context):
        raise PermissionError(_message_block_message(privacy_context))

    conversation_id = _get_direct_conversation_id(user_id, other_user_id)
    if conversation_id is None:
        conversation_id = f"conv_{uuid4().hex[:12]}"
        now = _now_iso()
        get_collection("conversations").insert_one(
            {
                "id": conversation_id,
                "participantIds": [user_id, other_user_id],
                "createdAt": now,
                "updatedAt": now,
            }
        )

    row = _get_conversation_row_for_user(user_id, conversation_id)
    return row if row is not None else {}


def get_conversation_for_user(user_id: str, conversation_id: str) -> dict | None:
    return _get_conversation_row_for_user(user_id, conversation_id)


def list_messages_for_conversation(user_id: str, conversation_id: str) -> list[dict] | None:
    membership = get_collection("conversations").find_one(
        {"id": conversation_id, "participantIds": user_id}
    )
    if membership is None:
        return None

    messages = list(
        get_collection("messages")
        .find({"conversationId": conversation_id})
        .sort([("createdAt", 1), ("id", 1)])
    )
    sender_ids = list({msg.get("senderUserId") or msg.get("sender_user_id") for msg in messages})
    senders = {
        user["id"]: user
        for user in get_collection("users").find({"id": {"$in": [sid for sid in sender_ids if sid]}})
    }
    return [
        _serialize_message_doc(message, senders.get(message.get("senderUserId") or message.get("sender_user_id")))
        for message in messages
    ]


def send_message(user_id: str, conversation_id: str, body: str) -> tuple[dict, str]:
    cleaned_body = body.strip()
    if len(cleaned_body) < 1:
        raise ValueError("Message cannot be empty.")
    if len(cleaned_body) > 1000:
        raise ValueError("Message must be 1000 characters or fewer.")

    conversation = get_collection("conversations").find_one({"id": conversation_id})
    if conversation is None:
        raise PermissionError("You are not part of this conversation.")

    participant_ids = list(conversation.get("participantIds") or conversation.get("participant_ids") or [])
    if user_id not in participant_ids:
        raise PermissionError("You are not part of this conversation.")
    if len(participant_ids) != 2:
        raise PermissionError("Only direct conversations are supported.")

    other_user_id = next(participant_id for participant_id in participant_ids if participant_id != user_id)
    if not are_friends(user_id, other_user_id):
        raise PermissionError("You can only message friends.")

    privacy_context = build_privacy_context(None, user_id, other_user_id)
    if not can_send_message_context(privacy_context):
        raise PermissionError(_message_block_message(privacy_context))

    message_id = f"msg_{uuid4().hex[:12]}"
    now = _now_iso()
    message_doc = {
        "id": message_id,
        "conversationId": conversation_id,
        "senderUserId": user_id,
        "body": cleaned_body,
        "createdAt": now,
        "isRead": False,
    }
    get_collection("messages").insert_one(message_doc)
    get_collection("conversations").update_one(
        {"id": conversation_id},
        {"$set": {"updatedAt": now}},
    )

    sender = get_collection("users").find_one({"id": user_id})
    return _serialize_message_doc(message_doc, sender), other_user_id


def mark_conversation_read(user_id: str, conversation_id: str) -> int | None:
    membership = get_collection("conversations").find_one(
        {"id": conversation_id, "participantIds": user_id}
    )
    if membership is None:
        return None

    result = get_collection("messages").update_many(
        {
            "conversationId": conversation_id,
            "senderUserId": {"$ne": user_id},
            "isRead": False,
        },
        {"$set": {"isRead": True}},
    )
    return int(result.modified_count or 0)
