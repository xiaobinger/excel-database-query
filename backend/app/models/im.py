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
    announcement = db.Column(db.Text, default='', comment='群公告')
    announcement_pinned = db.Column(db.Boolean, default=False, comment='群公告是否置顶')
    announcement_at = db.Column(db.DateTime, nullable=True, comment='公告更新时间')
    announcement_by = db.Column(db.Integer, nullable=True, comment='公告发布人ID')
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
            'announcement': self.announcement or '',
            'announcement_pinned': bool(self.announcement_pinned),
            'announcement_at': beijing_isoformat(self.announcement_at),
            'announcement_by': self.announcement_by,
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
    role = db.Column(db.String(20), default='member', comment='owner/admin/member')
    nickname = db.Column(db.String(120), default='', comment='我在本群的显示昵称')
    admin_muted = db.Column(db.Boolean, default=False, comment='是否被永久禁言')
    mute_until = db.Column(db.DateTime, nullable=True, comment='限时禁言截止时间')
    last_read_message_id = db.Column(db.Integer, default=0)
    cleared_before_id = db.Column(db.Integer, default=0, nullable=False, comment='删除私聊会话时已清除的消息ID水位，之后仅展示新消息')
    is_hidden = db.Column(db.Boolean, default=False, nullable=False, comment='私聊会话是否对当前成员隐藏，收到新消息后恢复')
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
    burn_seconds = db.Column(db.Integer, nullable=True, comment='阅后即焚展示秒数')
    expire_at = db.Column(db.DateTime, nullable=True, index=True, comment='阅后即焚过期时间')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def is_expired(self, now=None):
        if not self.expire_at:
            return False
        return (now or datetime.utcnow()) >= self.expire_at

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
        expired = self.is_expired()
        if self.is_recalled:
            payload = {}
        elif expired:
            payload = {}
        data = {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'sender_id': self.sender_id,
            'sender_name': self.sender_name or '',
            'sender_avatar': sender_avatar or '',
            'msg_type': self.msg_type,
            'content': '' if (self.is_recalled or expired) else (self.content or ''),
            'payload': payload,
            'is_recalled': bool(self.is_recalled),
            'recalled_at': beijing_isoformat(self.recalled_at),
            'burn_seconds': self.burn_seconds,
            'expire_at': beijing_isoformat(self.expire_at) if self.expire_at else None,
            'is_expired': bool(expired and not self.is_recalled),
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


class ImMessageHidden(db.Model):
    """成员删除消息仅对自己不可见，不影响其他成员。"""
    __tablename__ = 'im_message_hidden'
    __table_args__ = (
        db.UniqueConstraint('message_id', 'user_id', name='uq_im_hidden_message_user'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    message_id = db.Column(db.Integer, db.ForeignKey('im_messages.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ImGroupBot(db.Model):
    """群专属 AI 机器人配置，仅系统超级管理员可在所在群维护。"""
    __tablename__ = 'im_group_bots'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('im_conversations.id'), unique=True, nullable=False)
    name = db.Column(db.String(120), default='AI 助手', nullable=False)
    avatar = db.Column(db.String(255), default='')
    personality = db.Column(db.String(500), default='')
    speaking_style = db.Column(db.String(500), default='')
    proactive_enabled = db.Column(db.Boolean, default=False)
    proactive_probability = db.Column(db.Integer, default=20)
    cooldown_minutes = db.Column(db.Integer, default=10)
    enabled_tools = db.Column(db.Text, comment='启用的内置AI工具名称列表JSON，空表示不启用工具')
    mcp_server_ids = db.Column(db.Text, comment='授予的MCP Server ID列表JSON')
    skill_ids = db.Column(db.Text, comment='注入的Skills ID列表JSON')
    model_config_id = db.Column(db.Integer, comment='固定使用的AI模型配置ID，为空时走系统模型路由策略')
    last_replied_at = db.Column(db.DateTime, nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @staticmethod
    def _load_list(value, cast=None):
        if not value:
            return []
        try:
            data = json.loads(value)
        except (TypeError, ValueError):
            return []
        if not isinstance(data, list):
            return []
        if cast is None:
            return data
        result = []
        for item in data:
            try:
                result.append(cast(item))
            except (TypeError, ValueError):
                continue
        return result

    def get_enabled_tools(self) -> list:
        """启用的内置工具名称列表；空列表表示不启用任何工具"""
        return self._load_list(self.enabled_tools, str)

    def set_enabled_tools(self, tools: list):
        self.enabled_tools = json.dumps([str(t) for t in (tools or [])], ensure_ascii=False)

    def get_mcp_server_ids(self) -> list:
        return self._load_list(self.mcp_server_ids, int)

    def set_mcp_server_ids(self, ids: list):
        self.mcp_server_ids = json.dumps([int(i) for i in (ids or [])]) if ids else None

    def get_skill_ids(self) -> list:
        return self._load_list(self.skill_ids, int)

    def set_skill_ids(self, ids: list):
        self.skill_ids = json.dumps([int(i) for i in (ids or [])]) if ids else None

    def to_dict(self):
        return {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'name': self.name or 'AI 助手',
            'avatar': self.avatar or '',
            'personality': self.personality or '',
            'speaking_style': self.speaking_style or '',
            'proactive_enabled': bool(self.proactive_enabled),
            'proactive_probability': self.proactive_probability or 0,
            'cooldown_minutes': self.cooldown_minutes or 0,
            'enabled_tools': self.get_enabled_tools(),
            'mcp_server_ids': self.get_mcp_server_ids(),
            'skill_ids': self.get_skill_ids(),
            'model_config_id': self.model_config_id or None,
            'last_replied_at': beijing_isoformat(self.last_replied_at),
            'created_by': self.created_by,
            'created_at': beijing_isoformat(self.created_at),
        }
