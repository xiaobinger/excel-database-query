from datetime import datetime
import json
from app import db
from app.utils.helpers import beijing_isoformat


class ImConversation(db.Model):
    __tablename__ = 'im_conversations'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    type = db.Column(db.String(20), default='private', nullable=False, comment='private/group')
    name = db.Column(db.String(120), comment='群聊名称')
    pair_key = db.Column(db.String(64), unique=True, comment='私聊唯一键 min_id:max_id')
    owner_id = db.Column(db.Integer, comment='群主ID')
    last_message_id = db.Column(db.Integer, default=0)
    last_message_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'type': self.type,
            'name': self.name or '',
            'pair_key': self.pair_key,
            'owner_id': self.owner_id,
            'last_message_id': self.last_message_id or 0,
            'last_message_at': beijing_isoformat(self.last_message_at),
            'created_at': beijing_isoformat(self.created_at),
        }


class ImConversationMember(db.Model):
    __tablename__ = 'im_conversation_members'
    __table_args__ = (
        db.UniqueConstraint('conversation_id', 'user_id', name='uq_im_member_conv_user'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('im_conversations.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    role = db.Column(db.String(20), default='member', comment='owner/member')
    last_read_message_id = db.Column(db.Integer, default=0)
    is_pinned = db.Column(db.Boolean, default=False)
    is_muted = db.Column(db.Boolean, default=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)


class ImMessage(db.Model):
    __tablename__ = 'im_messages'
    __table_args__ = (
        db.Index('ix_im_messages_conv_id', 'conversation_id', 'id'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('im_conversations.id'), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, comment='发送者ID，AI消息为NULL')
    sender_name = db.Column(db.String(120), default='', comment='发送者显示名快照')
    msg_type = db.Column(db.String(30), default='text', nullable=False, comment='text/share/forward_bundle/file/voice/ai/system')
    content = db.Column(db.Text, default='')
    payload = db.Column(db.Text, comment='JSON载荷')
    client_uuid = db.Column(db.String(80), comment='客户端幂等ID')
    is_recalled = db.Column(db.Boolean, default=False)
    recalled_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def get_payload(self):
        if self.payload:
            try:
                return json.loads(self.payload)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    def set_payload(self, payload):
        self.payload = json.dumps(payload, ensure_ascii=False) if payload else None

    def to_dict(self, viewer_id=None, sender_avatar=None):
        payload = self.get_payload()
        if self.is_recalled:
            payload = {}
        data = {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'sender_id': self.sender_id,
            'sender_name': self.sender_name or '',
            'sender_avatar': sender_avatar or '',
            'msg_type': self.msg_type,
            'content': '' if self.is_recalled else (self.content or ''),
            'payload': payload,
            'is_recalled': bool(self.is_recalled),
            'recalled_at': beijing_isoformat(self.recalled_at),
            'created_at': beijing_isoformat(self.created_at),
        }
        if viewer_id is not None:
            data['is_mine'] = self.sender_id == viewer_id
        return data


class ImPresence(db.Model):
    __tablename__ = 'im_presence'

    user_id = db.Column(db.Integer, primary_key=True)
    last_seen_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    active_conversation_id = db.Column(db.Integer, default=0)


class ImStarContact(db.Model):
    __tablename__ = 'im_star_contacts'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'contact_id', name='uq_im_star_user_contact'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    contact_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
