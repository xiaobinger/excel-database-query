from datetime import datetime
import json
from app import db
from app.utils.helpers import beijing_isoformat


class ChatShare(db.Model):
    __tablename__ = 'chat_shares'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    share_token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    sharer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    source_chat_id = db.Column(db.Integer, comment='来源AI会话ID')
    source_title = db.Column(db.String(200), default='')
    scope = db.Column(db.String(20), default='session', comment='session/messages')
    message_ids = db.Column(db.Text, comment='被选中的消息ID列表JSON')
    snapshot = db.Column(db.Text, comment='归一化后的不可变快照JSON')
    options = db.Column(db.Text, comment='分享选项JSON')
    sensitive_hits = db.Column(db.Text, comment='敏感命中JSON')
    ai_summary = db.Column(db.String(500), comment='AI生成的摘要')
    block_count = db.Column(db.Integer, default=0)
    char_count = db.Column(db.Integer, default=0)
    view_count = db.Column(db.Integer, default=0)
    revoked_at = db.Column(db.DateTime, nullable=True)
    # 会话广场
    is_plaza = db.Column(db.Boolean, default=False)
    plaza_status = db.Column(db.String(20), default='none', comment='none/pending/approved/rejected')
    plaza_title = db.Column(db.String(200), comment='广场标题')
    plaza_description = db.Column(db.String(500), comment='广场简介')
    plaza_reject_reason = db.Column(db.String(300))
    plaza_reviewed_by = db.Column(db.Integer)
    plaza_reviewed_at = db.Column(db.DateTime, nullable=True)
    fork_count = db.Column(db.Integer, default=0)
    # 外部临时链接
    external_enabled = db.Column(db.Boolean, default=False)
    external_token = db.Column(db.String(64), unique=True, nullable=True, index=True)
    external_password_hash = db.Column(db.String(256), nullable=True)
    external_expires_at = db.Column(db.DateTime, nullable=True)
    external_max_views = db.Column(db.Integer, default=0, comment='0表示不限')
    external_views = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_json(self, text):
        if text:
            try:
                return json.loads(text)
            except (json.JSONDecodeError, TypeError):
                return None
        return None

    def get_snapshot(self):
        return self.get_json(self.snapshot)

    def get_sensitive_hits(self):
        return self.get_json(self.sensitive_hits) or []

    def get_options(self):
        return self.get_json(self.options) or {}

    def get_message_ids(self):
        return self.get_json(self.message_ids) or []

    def is_revoked(self):
        return self.revoked_at is not None

    def to_dict(self, include_snapshot=False, include_internal=False):
        from app.models.user import User
        sharer = User.query.get(self.sharer_id) if self.sharer_id else None
        data = {
            'id': self.id,
            'share_token': self.share_token,
            'sharer_id': self.sharer_id,
            'sharer_name': (sharer.display_name or sharer.username) if sharer else '未知用户',
            'source_chat_id': self.source_chat_id,
            'source_title': self.source_title or '',
            'scope': self.scope,
            'message_ids': self.get_message_ids(),
            'block_count': self.block_count or 0,
            'char_count': self.char_count or 0,
            'ai_summary': self.ai_summary or '',
            'view_count': self.view_count or 0,
            'fork_count': self.fork_count or 0,
            'is_revoked': self.is_revoked(),
            'is_plaza': bool(self.is_plaza),
            'plaza_status': self.plaza_status or 'none',
            'plaza_title': self.plaza_title or '',
            'plaza_description': self.plaza_description or '',
            'plaza_reject_reason': self.plaza_reject_reason or '',
            'external_enabled': bool(self.external_enabled),
            'external_expires_at': beijing_isoformat(self.external_expires_at),
            'external_max_views': self.external_max_views or 0,
            'external_views': self.external_views or 0,
            'external_requires_password': bool(self.external_password_hash),
            'created_at': beijing_isoformat(self.created_at),
            'revoked_at': beijing_isoformat(self.revoked_at),
        }
        if include_snapshot:
            data['snapshot'] = self.get_snapshot()
        if include_internal:
            data['sensitive_hits'] = self.get_sensitive_hits()
            data['options'] = self.get_options()
            data['external_token'] = self.external_token
        return data


class ChatShareDelivery(db.Model):
    __tablename__ = 'chat_share_deliveries'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    share_id = db.Column(db.Integer, db.ForeignKey('chat_shares.id'), nullable=False, index=True)
    message_id = db.Column(db.Integer, comment='IM消息ID')
    recipient_id = db.Column(db.Integer, comment='接收者用户ID（群聊时为空）')
    target_conversation_id = db.Column(db.Integer, comment='投递到的IM会话ID')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ChatShareImageLog(db.Model):
    __tablename__ = 'chat_share_image_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    share_id = db.Column(db.Integer, db.ForeignKey('chat_shares.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    pages = db.Column(db.Integer, default=1)
    redacted = db.Column(db.Boolean, default=True)
    template = db.Column(db.String(30), default='card')
    trace_code = db.Column(db.String(40), default='')
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ChatShareExternalLog(db.Model):
    __tablename__ = 'chat_share_external_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    share_id = db.Column(db.Integer, db.ForeignKey('chat_shares.id'), nullable=False, index=True)
    action = db.Column(db.String(20), default='view', comment='view/password_fail/expired')
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
