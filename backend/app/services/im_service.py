"""内部 IM 服务：会话、消息、轮询、通讯录、转发、@AI。"""
from datetime import datetime, timedelta
import json
import random
import threading
import uuid

from flask import current_app
from sqlalchemy import or_, and_, func

from app import db
from app.models.im import (
    ImConversation, ImConversationMember, ImMessage, ImPresence, ImStarContact,
    ImMessageHidden, ImGroupBot,
)
from app.models.user import User
from app.models.system_config import SystemConfig
from app.utils.helpers import beijing_isoformat
from app.services.chat_share_service import get_system_flag, get_system_int
from app.services.org_scope_service import can_access_user, scope_query_filter

ONLINE_THRESHOLD_SECONDS = 40
RECALL_WINDOW_SECONDS = 120


def _display_name(user):
    if not user:
        return '未知用户'
    return user.display_name or user.username or f'用户{user.id}'


def _serialize_user_brief(user, online_map=None, star_ids=None):
    if not user:
        return None
    online = False
    if online_map is not None:
        online = online_map.get(user.id, False)
    return {
        'id': user.id,
        'username': user.username,
        'display_name': _display_name(user),
        'avatar': user.avatar or '',
        'gender': user.gender or '',
        'phone': user.phone or '',
        'role_id': user.role_id,
        'role_name': user.role.name if user.role else '',
        'company_id': user.company_id,
        'company_name': user.company.name if user.company else '',
        'department_id': user.department_id,
        'department_name': user.department.name if user.department else '',
        'online': online,
        'starred': bool(star_ids and user.id in star_ids),
    }


class ImService:
    @staticmethod
    def get_member(conv_id, user_id):
        return ImConversationMember.query.filter_by(
            conversation_id=conv_id, user_id=user_id
        ).first()

    @staticmethod
    def _visible_messages_query(user_id):
        hidden = db.session.query(ImMessageHidden.message_id).filter(
            ImMessageHidden.user_id == user_id
        )
        return ImMessage.query.filter(~ImMessage.id.in_(hidden))

    @staticmethod
    def _member_visibility_filter(member_rows):
        """按成员的会话清除水位过滤消息：删除私聊后旧消息不再可见。"""
        conds = [
            and_(
                ImMessage.conversation_id == m.conversation_id,
                ImMessage.id > (m.cleared_before_id or 0),
            )
            for m in member_rows
        ]
        return or_(*conds) if conds else None

    @staticmethod
    def _is_group_manager(member):
        return bool(member and member.role in ('owner', 'admin'))

    @staticmethod
    def _assert_group_manager(conv, user):
        member = ImService.get_member(conv.id, user.id)
        if not ImService._is_group_manager(member):
            raise PermissionError('只有群主或群管理员可以执行此操作')
        return member

    @staticmethod
    def _assert_manageable_target(actor_member, target_member):
        if not target_member:
            raise ValueError('该用户不在群聊中')
        if target_member.role == 'owner':
            raise PermissionError('不能对群主执行此操作')
        if actor_member.role == 'admin' and target_member.role != 'member':
            raise PermissionError('群管理员只能管理普通成员')

    @staticmethod
    def assert_can_speak(conv, user_id):
        if conv.type != 'group':
            return
        member = ImService.get_member(conv.id, user_id)
        if not member:
            raise PermissionError('您已不在该群聊中')
        now = datetime.utcnow()
        if member.admin_muted:
            raise PermissionError('您已被群主或管理员永久禁言')
        if member.mute_until and member.mute_until > now:
            remaining = max(1, int((member.mute_until - now).total_seconds() // 60) + 1)
            raise PermissionError(f'您已被禁言，剩余约 {remaining} 分钟')
        if member.mute_until:
            member.mute_until = None

    # ------------------------------------------------------------------
    # 会话
    # ------------------------------------------------------------------
    @staticmethod
    def get_or_create_private(user_a, user_b):
        if user_a == user_b:
            raise ValueError('不能与自己创建会话')
        low, high = sorted([int(user_a), int(user_b)])
        pair_key = f'private:{low}:{high}'
        conv = ImConversation.query.filter_by(pair_key=pair_key).first()
        if conv:
            return conv
        conv = ImConversation(type='private', pair_key=pair_key, last_message_at=datetime.utcnow())
        db.session.add(conv)
        db.session.flush()
        for uid in (low, high):
            db.session.add(ImConversationMember(conversation_id=conv.id, user_id=uid, role='member'))
        db.session.commit()
        return conv

    @staticmethod
    def get_or_create_system_conversation(user_id):
        pair_key = f'system:{int(user_id)}'
        conv = ImConversation.query.filter_by(pair_key=pair_key).first()
        if conv:
            return conv
        conv = ImConversation(
            type='system', name='系统通知', pair_key=pair_key,
            last_message_at=datetime.utcnow(),
        )
        db.session.add(conv)
        db.session.flush()
        db.session.add(ImConversationMember(conversation_id=conv.id, user_id=int(user_id), role='member'))
        db.session.commit()
        return conv

    @staticmethod
    def send_system_notification(user_id, title, content, payload=None):
        """向用户发送内部系统通知（写入该用户的系统通知会话）。"""
        conv = ImService.get_or_create_system_conversation(user_id)
        body = f'【{title}】\n{content}' if title else content
        full_payload = {'system_notify': True}
        if payload:
            full_payload.update(payload)
        return ImService.create_message(
            conv, None, '系统通知', 'text', body, full_payload, commit=True
        )

    @staticmethod
    def _notification_preview(msg_type, content, payload, burn_seconds):
        if burn_seconds:
            return '[阅后即焚消息]'
        if msg_type == 'share':
            return content or '[分享]'
        if msg_type == 'file':
            name = (payload or {}).get('name') or ''
            return f'[文件] {name}' if name else '[文件]'
        if msg_type == 'voice':
            return '[语音消息]'
        if msg_type == 'forward_bundle':
            return '[合并转发消息]'
        text = (content or '').strip().replace('\n', ' ')
        return text[:200] + ('...' if len(text) > 200 else '')

    @staticmethod
    def _notify_im_dingtalk(conv_id, conv_type, conv_name, msg_id, sender_id, sender_name,
                            msg_type, content, payload, burn_seconds):
        if conv_type not in ('private', 'group') or not sender_id:
            return False
        if not get_system_flag('im_dingtalk_notify_enabled', False):
            return False
        target_ids = []
        if conv_type == 'private':
            rows = ImConversationMember.query.filter_by(conversation_id=conv_id).all()
            target_ids = [r.user_id for r in rows if r.user_id != sender_id]
        else:
            payload = payload or {}
            mention_ids = []
            for item in payload.get('mentions') or []:
                if isinstance(item, dict) and item.get('id'):
                    try:
                        mention_ids.append(int(item['id']))
                    except (TypeError, ValueError):
                        continue
            if payload.get('mention_all'):
                rows = ImConversationMember.query.filter_by(conversation_id=conv_id).all()
                mention_ids = [r.user_id for r in rows if r.user_id != sender_id]
            target_ids = [uid for uid in dict.fromkeys(mention_ids) if uid != sender_id]
        if not target_ids:
            return False
        users = User.query.filter(User.id.in_(target_ids)).all()
        phones = list(dict.fromkeys(
            (u.phone or '').strip() for u in users if (u.phone or '').strip()
        ))
        if not phones:
            return False
        preview = ImService._notification_preview(msg_type, content, payload, burn_seconds)
        if conv_type == 'private':
            title = f'新私信：{sender_name}'
            text = f'### {title}\n\n**发送人**：{sender_name}\n\n**内容**：{preview}\n\n请登录系统查看内部消息。'
        else:
            title = f'群聊 @ 提醒：{conv_name or "群聊"}'
            text = f'### {title}\n\n**群聊**：{conv_name or "群聊"}\n\n**发送人**：{sender_name}\n\n**内容**：{preview}'
        text += '\n\n' + ' '.join(f'@{p}' for p in phones)
        from app.services import dingtalk_service
        return dingtalk_service.send_dingtalk_markdown(title, text, at_mobiles=phones)

    @staticmethod
    def create_group(owner_id, name, member_ids):
        member_ids = [int(m) for m in (member_ids or []) if str(m).isdigit()]
        member_ids = [m for m in dict.fromkeys(member_ids) if m != int(owner_id)]
        if not member_ids:
            raise ValueError('请至少选择一个群成员')
        name = (name or '').strip()
        if not name:
            raise ValueError('请填写群聊名称')
        owner = User.query.get(int(owner_id))
        # 校验成员均在通讯录可见范围内
        valid_targets = []
        for uid in member_ids:
            user = User.query.filter_by(id=uid, is_active=True).first()
            if not user:
                continue
            if not can_access_user(owner, user, 'contact'):
                raise PermissionError(f'{_display_name(user)} 不在您的通讯录可见范围内，无法拉入群聊')
            valid_targets.append(user)
        if not valid_targets:
            raise ValueError('请至少选择一个群成员')
        conv = ImConversation(
            type='group', name=name[:120], owner_id=int(owner_id),
            pair_key=None, last_message_at=datetime.utcnow(),
        )
        db.session.add(conv)
        db.session.flush()
        db.session.add(ImConversationMember(
            conversation_id=conv.id, user_id=int(owner_id), role='owner'
        ))
        for user in valid_targets:
            db.session.add(ImConversationMember(
                conversation_id=conv.id, user_id=user.id, role='member'
            ))
        sys_msg = ImMessage(
            conversation_id=conv.id,
            sender_id=None,
            sender_name='系统',
            msg_type='system',
            content=f'{_display_name(User.query.get(owner_id))} 创建了群聊',
        )
        db.session.add(sys_msg)
        db.session.flush()
        conv.last_message_id = sys_msg.id
        db.session.commit()
        return conv

    @staticmethod
    def get_conversation_for_user(conv_id, user_id):
        member = ImConversationMember.query.filter_by(
            conversation_id=conv_id, user_id=user_id
        ).first()
        if not member:
            return None
        return ImConversation.query.get(conv_id)

    @staticmethod
    def member_ids(conv_id):
        rows = ImConversationMember.query.filter_by(conversation_id=conv_id).all()
        return [r.user_id for r in rows]

    @staticmethod
    def _presence_online_map(user_ids):
        if not user_ids:
            return {}
        threshold = datetime.utcnow() - timedelta(seconds=ONLINE_THRESHOLD_SECONDS)
        rows = ImPresence.query.filter(
            ImPresence.user_id.in_(user_ids), ImPresence.last_seen_at >= threshold
        ).all()
        return {row.user_id: True for row in rows}

    @staticmethod
    def _preview_message(msg):
        if not msg:
            return None
        if msg.is_recalled:
            return {
                'id': msg.id, 'msg_type': 'recalled', 'content': '该消息已被撤回',
                'sender_id': msg.sender_id, 'sender_name': msg.sender_name,
                'created_at': beijing_isoformat(msg.created_at),
            }
        if msg.is_expired():
            return {
                'id': msg.id, 'msg_type': 'expired', 'content': '该消息已过期',
                'sender_id': msg.sender_id, 'sender_name': msg.sender_name,
                'created_at': beijing_isoformat(msg.created_at),
            }
        content = msg.content or ''
        if msg.msg_type == 'share':
            payload = msg.get_payload()
            content = '[分享] ' + (payload.get('title') or 'AI 对话')
        elif msg.msg_type == 'forward_bundle':
            content = '[合并转发的聊天记录]'
        elif msg.msg_type == 'file':
            payload = msg.get_payload()
            content = '[文件] ' + (payload.get('name') or content.replace('[文件]', '').strip() or '文件')
        elif msg.msg_type == 'voice':
            payload = msg.get_payload()
            content = f"[语音] {int(round(float(payload.get('duration') or 0))) or 1}\""
        elif msg.msg_type == 'ai':
            content = content[:60]
        if msg.burn_seconds:
            content = '[阅后即焚] ' + content
        sender_avatar = ''
        if msg.sender_id:
            sender = User.query.get(msg.sender_id)
            sender_avatar = (sender.avatar or '') if sender else ''
        return {
            'id': msg.id,
            'msg_type': msg.msg_type,
            'content': content[:120],
            'sender_id': msg.sender_id,
            'sender_name': msg.sender_name or '',
            'sender_avatar': sender_avatar,
            'created_at': beijing_isoformat(msg.created_at),
        }

    @staticmethod
    def serialize_messages(rows, viewer_id):
        rows = list(rows or [])
        sender_ids = {m.sender_id for m in rows if m.sender_id}
        avatar_map = {}
        if sender_ids:
            for u in User.query.filter(User.id.in_(list(sender_ids))).all():
                avatar_map[u.id] = u.avatar or ''
        return [
            m.to_dict(viewer_id=viewer_id, sender_avatar=avatar_map.get(m.sender_id, ''))
            for m in rows
        ]

    @staticmethod
    def _resolve_mentions(conv, sender_id, content):
        """解析群聊文本中的 @成员，返回 payload 片段。"""
        if not conv or conv.type != 'group' or not content:
            return {}
        rows = ImConversationMember.query.filter_by(conversation_id=conv.id).all()
        member_ids = [r.user_id for r in rows if r.user_id != sender_id]
        if not member_ids:
            return {}
        users = User.query.filter(User.id.in_(member_ids)).all()
        member_map = {m.user_id: m for m in rows}
        text = content or ''
        lower = text.lower()
        raw_mention_all = ('@all' in lower) or ('@所有人' in text)
        # 仅群主和群管理员可以 @所有人，普通成员输入 @所有人 不触发全体提及。
        mention_all = raw_mention_all and ImService._is_group_manager(member_map.get(sender_id))
        mentioned = []
        for u in users:
            if mention_all:
                mentioned.append({'id': u.id, 'name': member_map[u.id].nickname or _display_name(u)})
                continue
            names = [member_map[u.id].nickname, u.display_name, u.username]
            if raw_mention_all and not mention_all:
                continue
            if any(n and (f'@{str(n).lower()}') in lower for n in names):
                mentioned.append({'id': u.id, 'name': member_map[u.id].nickname or _display_name(u)})
        if not mentioned:
            return {}
        return {'mentions': mentioned, 'mention_all': mention_all}

    @staticmethod
    def serialize_conversation(conv, viewer, online_map=None, star_ids=None):
        member = ImConversationMember.query.filter_by(
            conversation_id=conv.id, user_id=viewer.id
        ).first()
        if not member:
            return None
        members = ImConversationMember.query.filter_by(conversation_id=conv.id).all()
        member_user_ids = [m.user_id for m in members]
        peer = None
        if conv.type == 'private':
            peer_ids = [uid for uid in member_user_ids if uid != viewer.id]
            peer_user = User.query.get(peer_ids[0]) if peer_ids else None
            peer = _serialize_user_brief(peer_user, online_map, star_ids)
        cleared_before = member.cleared_before_id or 0
        unread = ImService._visible_messages_query(viewer.id).filter(
            ImMessage.conversation_id == conv.id,
            ImMessage.id > max(member.last_read_message_id or 0, cleared_before),
            or_(ImMessage.sender_id != viewer.id, ImMessage.sender_id.is_(None)),
            ImMessage.msg_type != 'system',
        ).count()
        last_message = ImService._visible_messages_query(viewer.id).filter(
            ImMessage.conversation_id == conv.id,
            ImMessage.id > cleared_before,
        ).order_by(ImMessage.id.desc()).first()
        member_users = {
            u.id: u for u in User.query.filter(User.id.in_(member_user_ids)).all()
        } if member_user_ids else {}
        now = datetime.utcnow()
        bot = ImGroupBot.query.filter_by(conversation_id=conv.id).first() if conv.type == 'group' else None
        return {
            'id': conv.id,
            'type': conv.type,
            'name': conv.name or '',
            'owner_id': conv.owner_id,
            'announcement': conv.announcement or '',
            'announcement_pinned': bool(conv.announcement_pinned),
            'announcement_at': beijing_isoformat(conv.announcement_at),
            'announcement_by': conv.announcement_by,
            'title': (
                '系统通知' if conv.type == 'system'
                else (conv.name if conv.type == 'group' else (peer['display_name'] if peer else '未知用户'))
            ),
            'peer': peer,
            'member_count': len(members),
            'members': [
                {
                    'id': m.user_id,
                    'role': m.role,
                    'nickname': m.nickname or '',
                    'display_name': m.nickname or _display_name(member_users.get(m.user_id)),
                    'username': member_users[m.user_id].username if member_users.get(m.user_id) else '',
                    'avatar': (member_users.get(m.user_id).avatar or '') if member_users.get(m.user_id) else '',
                    'gender': (member_users.get(m.user_id).gender or '') if member_users.get(m.user_id) else '',
                    'phone': (member_users.get(m.user_id).phone or '') if member_users.get(m.user_id) else '',
                    'role_id': member_users[m.user_id].role_id if member_users.get(m.user_id) else None,
                    'role_name': (member_users[m.user_id].role.name if member_users.get(m.user_id) and member_users[m.user_id].role else ''),
                    'company_id': member_users[m.user_id].company_id if member_users.get(m.user_id) else None,
                    'company_name': (member_users[m.user_id].company.name if member_users.get(m.user_id) and member_users[m.user_id].company else ''),
                    'department_id': member_users[m.user_id].department_id if member_users.get(m.user_id) else None,
                    'department_name': (member_users[m.user_id].department.name if member_users.get(m.user_id) and member_users[m.user_id].department else ''),
                    'online': bool(online_map.get(m.user_id)) if online_map else False,
                    'admin_muted': bool(m.admin_muted),
                    'mute_until': beijing_isoformat(m.mute_until),
                    'is_muted_by_admin': bool(m.admin_muted or (m.mute_until and m.mute_until > now)),
                }
                for m in members
            ] if conv.type == 'group' else [],
            'last_message': ImService._preview_message(last_message),
            'last_message_at': beijing_isoformat(
                last_message.created_at if last_message else conv.last_message_at
            ),
            'unread_count': unread,
            'is_pinned': bool(member.is_pinned),
            'is_muted': bool(member.is_muted),
            'my_role': member.role,
            'my_nickname': member.nickname or '',
            'can_manage_group': ImService._is_group_manager(member),
            'bot': bot.to_dict() if bot else None,
        }

    @staticmethod
    def list_conversations(user_id, with_details=True):
        members = ImConversationMember.query.filter_by(user_id=user_id, is_hidden=False).all()
        if not members:
            return []
        member_map = {m.conversation_id: m for m in members}
        convs = ImConversation.query.filter(
            ImConversation.id.in_(list(member_map.keys()))
        ).all()
        sorted_convs = sorted(
            convs,
            key=lambda c: (bool(member_map[c.id].is_pinned), c.last_message_at or datetime.min),
            reverse=True,
        )
        if not with_details:
            return sorted_convs
        all_user_ids = set()
        for c in convs:
            member_ids = [m.user_id for m in ImConversationMember.query.filter_by(conversation_id=c.id).all()]
            all_user_ids.update(member_ids)
        online_map = ImService._presence_online_map(all_user_ids)
        star_ids = {
            s.contact_id for s in ImStarContact.query.filter_by(user_id=user_id).all()
        }
        result = []
        for conv in sorted_convs:
            data = ImService.serialize_conversation(conv, User.query.get(user_id), online_map, star_ids)
            if data:
                result.append(data)
        return result

    # ------------------------------------------------------------------
    # 消息
    # ------------------------------------------------------------------
    @staticmethod
    def create_message(conv, sender_id, sender_name, msg_type, content, payload=None,
                       client_uuid=None, commit=True, burn_seconds=None):
        if not isinstance(conv, ImConversation):
            conv = ImConversation.query.get(conv)
        if not conv:
            raise ValueError('会话不存在')
        if client_uuid:
            existing = ImMessage.query.filter_by(
                conversation_id=conv.id, sender_id=sender_id, client_uuid=client_uuid
            ).first()
            if existing:
                return existing
        merged_payload = dict(payload or {})
        if (msg_type or 'text') in ('text', 'ai') and conv.type == 'group':
            mentions = ImService._resolve_mentions(conv, sender_id, content or '')
            if mentions:
                merged_payload.update(mentions)
        conv_id = conv.id
        conv_type = conv.type
        conv_name = conv.name or ''
        msg = ImMessage(
            conversation_id=conv.id,
            sender_id=sender_id,
            sender_name=(sender_name or '')[:120],
            msg_type=msg_type or 'text',
            content=content or '',
            client_uuid=client_uuid,
        )
        if merged_payload:
            msg.set_payload(merged_payload)
        if burn_seconds:
            try:
                seconds = int(burn_seconds)
            except (TypeError, ValueError):
                seconds = 0
            if seconds > 0:
                msg.burn_seconds = seconds
                msg.expire_at = datetime.utcnow() + timedelta(seconds=seconds)
        db.session.add(msg)
        db.session.flush()
        # 私聊会话被某成员删除后，有新消息到达时恢复显示（历史已清除的消息仍不可见）
        ImConversationMember.query.filter_by(
            conversation_id=conv.id, is_hidden=True
        ).update({'is_hidden': False}, synchronize_session=False)
        conv.last_message_id = msg.id
        conv.last_message_at = msg.created_at or datetime.utcnow()
        if sender_id:
            sender_member = ImConversationMember.query.filter_by(
                conversation_id=conv.id, user_id=sender_id
            ).first()
            if sender_member:
                sender_member.last_read_message_id = max(
                    sender_member.last_read_message_id or 0, msg.id
                )
        msg_id = msg.id
        if commit:
            db.session.commit()
            if sender_id:
                try:
                    ImService._notify_im_dingtalk(
                        conv_id, conv_type, conv_name, msg_id, sender_id, sender_name,
                        msg_type or 'text', content or '', merged_payload, burn_seconds,
                    )
                except Exception as exc:  # noqa: BLE001
                    current_app.logger.warning('IM 钉钉通知发送失败: %s', exc)
        return msg

    @staticmethod
    def mark_read(conv_id, user_id, last_message_id):
        member = ImConversationMember.query.filter_by(
            conversation_id=conv_id, user_id=user_id
        ).first()
        if not member:
            raise ValueError('无权访问该会话')
        latest_id = db.session.query(func.max(ImMessage.id)).filter(
            ImMessage.conversation_id == conv_id
        ).scalar() or 0
        try:
            target = int(last_message_id or 0)
        except (TypeError, ValueError):
            target = 0
        target = min(max(target, 0), latest_id)
        member.last_read_message_id = max(member.last_read_message_id or 0, target)
        db.session.commit()
        return member.last_read_message_id

    @staticmethod
    def recall_message(message_id, user):
        msg = ImMessage.query.get(message_id)
        if not msg:
            raise ValueError('消息不存在')
        member = ImConversationMember.query.filter_by(
            conversation_id=msg.conversation_id, user_id=user.id
        ).first()
        if not member:
            raise PermissionError('无权操作该消息')
        if msg.sender_id != user.id and not user.is_admin():
            raise PermissionError('只能撤回自己发送的消息')
        if msg.is_recalled:
            return msg
        if not user.is_admin() and msg.created_at:
            if datetime.utcnow() - msg.created_at > timedelta(seconds=RECALL_WINDOW_SECONDS):
                raise ValueError('超过 2 分钟的消息无法撤回')
        msg.is_recalled = True
        msg.recalled_at = datetime.utcnow()
        msg.payload = None
        msg.content = ''
        db.session.commit()
        return msg

    @staticmethod
    def update_presence(user_id, active_conversation_id=None):
        presence = ImPresence.query.get(user_id)
        now = datetime.utcnow()
        if not presence:
            presence = ImPresence(user_id=user_id, last_seen_at=now,
                                  active_conversation_id=active_conversation_id or 0)
            db.session.add(presence)
        else:
            presence.last_seen_at = now
            if active_conversation_id is not None:
                presence.active_conversation_id = int(active_conversation_id or 0)
        db.session.commit()

    @staticmethod
    def poll(user_id, after_message_id=0, active_conversation_id=None, init=False,
             include_conversations=True):
        ImService.update_presence(user_id, active_conversation_id)
        member_rows = ImConversationMember.query.filter_by(user_id=user_id).all()
        conv_ids = [m.conversation_id for m in member_rows]

        latest_id = 0
        if conv_ids:
            latest_id = db.session.query(func.max(ImMessage.id)).filter(
                ImMessage.conversation_id.in_(conv_ids)
            ).scalar() or 0

        try:
            after_id = int(after_message_id or 0)
        except (TypeError, ValueError):
            after_id = 0

        messages = []
        has_more = False
        last_returned_id = 0
        visibility_filter = ImService._member_visibility_filter(member_rows)
        if conv_ids and not init:
            query = ImService._visible_messages_query(user_id).filter(
                ImMessage.conversation_id.in_(conv_ids),
                ImMessage.id > after_id,
            )
            if visibility_filter is not None:
                query = query.filter(visibility_filter)
            rows = query.order_by(ImMessage.id.asc()).limit(201).all()
            has_more = len(rows) > 200
            rows = rows[:200]
            messages = ImService.serialize_messages(rows, user_id)
            if rows:
                last_returned_id = rows[-1].id
        elif conv_ids and init and after_id == 0:
            # 登录初始化时返回未读的他人消息，用于前端恢复/弹出未处理的消息提醒
            unread_conds = [
                and_(
                    ImMessage.conversation_id == m.conversation_id,
                    ImMessage.id > max(m.last_read_message_id or 0, m.cleared_before_id or 0),
                )
                for m in member_rows
            ]
            query = ImService._visible_messages_query(user_id).filter(
                or_(*unread_conds),
                ImMessage.msg_type != 'system',
                or_(ImMessage.sender_id.is_(None), ImMessage.sender_id != user_id),
            ).order_by(ImMessage.id.desc())
            rows = list(reversed(query.limit(200).all()))
            messages = ImService.serialize_messages(rows, user_id)
            has_more = len(rows) >= 200

        conversations = ImService.list_conversations(user_id) if include_conversations else []
        unread_total = sum(c['unread_count'] for c in conversations)
        # 游标只推进到本次实际返回的最后一条消息；还有更多时不能直接跳到全局最新 ID，
        # 否则中间未拉取的消息会被永久跳过。
        if has_more and last_returned_id:
            cursor = last_returned_id
        else:
            cursor = max(after_id, latest_id, last_returned_id)
        return {
            'cursor': cursor,
            'has_more': has_more,
            'messages': messages,
            'conversations': conversations,
            'unread_total': unread_total,
            'server_time': beijing_isoformat(datetime.utcnow()),
        }

    # ------------------------------------------------------------------
    # 通讯录
    # ------------------------------------------------------------------
    @staticmethod
    def contacts(user, q=''):
        # 通讯录展示范围内全部在职用户，不要求目标用户具备 IM 菜单权限
        query = User.query.filter(User.is_active == True, User.id != user.id)  # noqa: E712
        # 按角色配置的通讯录可见范围过滤（公司/部门/全部）
        query = scope_query_filter(query, user, 'contact')
        if q:
            like = f'%{q.strip()}%'
            query = query.filter(or_(User.display_name.ilike(like), User.username.ilike(like)))
        users = query.order_by(User.id.asc()).all()
        online_map = ImService._presence_online_map([u.id for u in users])
        star_ids = {s.contact_id for s in ImStarContact.query.filter_by(user_id=user.id).all()}
        result = [_serialize_user_brief(u, online_map, star_ids) for u in users]
        result.sort(key=lambda x: (
            not x['starred'], x['company_name'] or '未分配公司',
            x['department_name'] or '未分配部门', x['role_name'], x['display_name'],
        ))
        return result

    @staticmethod
    def toggle_star(user_id, contact_id, starred=None):
        existing = ImStarContact.query.filter_by(
            user_id=user_id, contact_id=contact_id
        ).first()
        if existing:
            if starred is True:
                return True
            db.session.delete(existing)
            db.session.commit()
            return False
        user = User.query.get(user_id)
        contact = User.query.get(contact_id)
        if not contact or contact.id == user_id:
            raise ValueError('无效的联系人')
        if not can_access_user(user, contact, 'contact'):
            raise PermissionError('该联系人不在您的通讯录可见范围内')
        db.session.add(ImStarContact(user_id=user_id, contact_id=contact_id))
        db.session.commit()
        return True

    # ------------------------------------------------------------------
    # 搜索 / 转发
    # ------------------------------------------------------------------
    @staticmethod
    def search_messages(user_id, q, limit=50):
        q = (q or '').strip()
        if not q:
            return []
        member_rows = ImConversationMember.query.filter_by(user_id=user_id).all()
        conv_ids = [m.conversation_id for m in member_rows]
        if not conv_ids:
            return []
        query = ImService._visible_messages_query(user_id).filter(
            ImMessage.conversation_id.in_(conv_ids),
            ImMessage.is_recalled == False,  # noqa: E712
            ImMessage.msg_type != 'system',
            or_(ImMessage.expire_at.is_(None), ImMessage.expire_at > datetime.utcnow()),
            ImMessage.content.ilike(f'%{q}%'),
        )
        visibility_filter = ImService._member_visibility_filter(member_rows)
        if visibility_filter is not None:
            query = query.filter(visibility_filter)
        rows = query.order_by(ImMessage.id.desc()).limit(limit).all()
        conv_map = {
            c.id: c for c in ImConversation.query.filter(
                ImConversation.id.in_(list({r.conversation_id for r in rows}))
            ).all()
        }
        result = []
        for msg in rows:
            conv = conv_map.get(msg.conversation_id)
            conv_title = '会话'
            if conv:
                if conv.type == 'group':
                    conv_title = conv.name or '群聊'
                else:
                    ids = ImService.member_ids(conv.id)
                    peer_id = next((i for i in ids if i != user_id), None)
                    conv_title = _display_name(User.query.get(peer_id)) if peer_id else '会话'
            item = ImService.serialize_messages([msg], user_id)[0]
            item['conversation_title'] = conv_title
            result.append(item)
        return result

    @staticmethod
    def _sanitize_forward_payload(msg):
        if msg.is_recalled:
            return {'msg_type': 'recalled', 'content': '该消息已被撤回', 'payload': {}}
        if msg.is_expired():
            return {'msg_type': 'expired', 'content': '该消息已过期', 'payload': {}}
        payload = msg.get_payload()
        if msg.msg_type == 'share':
            payload = {
                'share_id': payload.get('share_id'),
                'share_token': payload.get('share_token'),
                'title': payload.get('title'),
                'summary': payload.get('summary'),
                'sharer_name': payload.get('sharer_name'),
                'block_count': payload.get('block_count', 0),
                'note': payload.get('note', ''),
            }
        elif msg.msg_type == 'forward_bundle':
            payload = {
                'title': payload.get('title', '合并转发的聊天记录'),
                'count': payload.get('count', len(payload.get('messages', []))),
                'messages': payload.get('messages', []),
            }
        elif msg.msg_type == 'file':
            payload = {
                'url': payload.get('url', ''),
                'name': payload.get('name', ''),
                'size': payload.get('size', 0),
                'ext': payload.get('ext', ''),
                'mime': payload.get('mime', ''),
            }
        elif msg.msg_type == 'voice':
            payload = {
                'url': payload.get('url', ''),
                'duration': payload.get('duration', 0),
                'size': payload.get('size', 0),
                'mime': payload.get('mime', ''),
                'name': payload.get('name', ''),
            }
        else:
            payload = {}
        return {
            'msg_type': msg.msg_type,
            'content': msg.content or '',
            'payload': payload,
            'sender_name': msg.sender_name or '',
            'created_at': beijing_isoformat(msg.created_at),
        }

    @staticmethod
    def forward_messages(user, message_ids, recipient_ids=None, conversation_ids=None):
        ids = [int(i) for i in (message_ids or []) if str(i).isdigit()]
        if not ids:
            raise ValueError('请选择要转发的消息')
        source_rows = ImMessage.query.filter(ImMessage.id.in_(ids)).order_by(ImMessage.id.asc()).all()
        hidden_ids = {
            row.message_id for row in ImMessageHidden.query.filter(
                ImMessageHidden.user_id == user.id,
                ImMessageHidden.message_id.in_(ids),
            ).all()
        }
        source_rows = [m for m in source_rows if m.id not in hidden_ids]
        # 校验用户对这些消息所在会话的访问权限，并过滤已随私聊会话清除的历史消息
        member_cache = {}
        filtered_rows = []
        for msg in source_rows:
            if msg.conversation_id not in member_cache:
                member_cache[msg.conversation_id] = ImConversationMember.query.filter_by(
                    conversation_id=msg.conversation_id, user_id=user.id
                ).first()
            member = member_cache[msg.conversation_id]
            if not member:
                raise PermissionError('无权转发该消息')
            if msg.id > (member.cleared_before_id or 0):
                filtered_rows.append(msg)
        source_rows = filtered_rows
        if not source_rows:
            raise ValueError('消息不存在')
        if any(m.is_recalled or m.is_expired() or m.burn_seconds for m in source_rows):
            raise ValueError('已撤回、已过期或阅后即焚的消息不可转发')

        sender_name = _display_name(user)
        targets = []  # [(conv, ...)]
        if recipient_ids:
            for rid in [int(r) for r in recipient_ids if str(r).isdigit()]:
                if rid == user.id:
                    continue
                recipient = User.query.filter_by(id=rid, is_active=True).first()
                if not recipient:
                    continue
                if not can_access_user(user, recipient, 'share'):
                    raise PermissionError(f'{_display_name(recipient)} 不在您的可分享范围内，无法转发')
                targets.append(ImService.get_or_create_private(user.id, rid))
        if conversation_ids:
            for cid in [int(c) for c in conversation_ids if str(c).isdigit()]:
                conv = ImService.get_conversation_for_user(cid, user.id)
                if not conv:
                    continue
                if conv.type == 'private':
                    members = ImService.member_ids(conv.id)
                    peer_id = next((i for i in members if i != user.id), None)
                    peer = User.query.get(peer_id) if peer_id else None
                    if peer and not can_access_user(user, peer, 'share'):
                        continue
                elif conv.type == 'group':
                    ImService.assert_can_speak(conv, user.id)
                    # 群内其他成员需均在可分享范围内
                    members = [i for i in ImService.member_ids(conv.id) if i != user.id]
                    if any(not can_access_user(user, User.query.get(mid), 'share')
                           for mid in members if User.query.get(mid)):
                        continue
                targets.append(conv)

        seen = set()
        results = []
        for conv in targets:
            if conv.id in seen:
                continue
            seen.add(conv.id)
            speaker_name = sender_name
            if conv.type == 'group':
                speaker = ImService.get_member(conv.id, user.id)
                speaker_name = (speaker.nickname if speaker else '') or sender_name
            if len(source_rows) == 1:
                src = source_rows[0]
                if src.msg_type == 'share':
                    payload = src.get_payload()
                    msg = ImService.create_message(
                        conv, user.id, speaker_name, 'share', src.content or '[分享] AI 对话', payload
                    )
                elif src.msg_type == 'forward_bundle':
                    payload = src.get_payload()
                    msg = ImService.create_message(
                        conv, user.id, speaker_name, 'forward_bundle',
                        src.content or '[合并转发的聊天记录]', payload
                    )
                elif src.msg_type == 'file':
                    payload = src.get_payload()
                    msg = ImService.create_message(
                        conv, user.id, speaker_name, 'file',
                        src.content or f"[文件] {payload.get('name') or '文件'}", payload
                    )
                elif src.msg_type == 'voice':
                    payload = src.get_payload()
                    msg = ImService.create_message(
                        conv, user.id, speaker_name, 'voice',
                        src.content or '[语音]', payload
                    )
                else:
                    msg = ImService.create_message(
                        conv, user.id, speaker_name, 'text', src.content or '', None
                    )
            else:
                bundle_messages = [ImService._sanitize_forward_payload(m) for m in source_rows]
                payload = {
                    'title': '合并转发的聊天记录',
                    'count': len(bundle_messages),
                    'messages': bundle_messages,
                }
                msg = ImService.create_message(
                    conv, user.id, speaker_name, 'forward_bundle',
                    f'[合并转发] {len(bundle_messages)} 条消息', payload
                )
            results.append((conv.id, msg))
        if not results:
            raise ValueError('请选择转发对象')
        return results

    # ------------------------------------------------------------------
    # 群管理
    # ------------------------------------------------------------------
    @staticmethod
    def update_conversation(conv_id, user, data):
        member = ImConversationMember.query.filter_by(
            conversation_id=conv_id, user_id=user.id
        ).first()
        if not member:
            raise PermissionError('无权访问该会话')
        conv = ImConversation.query.get(conv_id)
        if 'is_pinned' in data:
            member.is_pinned = bool(data.get('is_pinned'))
        if 'is_muted' in data:
            member.is_muted = bool(data.get('is_muted'))
        if 'nickname' in data:
            member.nickname = (data.get('nickname') or '').strip()[:120]
        if conv and conv.type == 'group':
            new_name = (data.get('name') or '').strip()
            if 'name' in data and not new_name:
                raise ValueError('群聊名称不能为空')
            if new_name:
                old_name = conv.name or '未命名群聊'
                conv.name = new_name[:120]
                if old_name != conv.name:
                    db.session.flush()
                    ImService.create_message(
                        conv, None, '系统', 'system',
                        f'{member.nickname or _display_name(user)} 将群聊名称从“{old_name}”修改为“{conv.name}”'
                    )
                    return conv
        db.session.commit()
        return conv

    @staticmethod
    def set_group_member_role(conv_id, user, target_id, role):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        if conv.owner_id != user.id:
            raise PermissionError('只有群主可以设置群管理员')
        if role not in ('admin', 'member'):
            raise ValueError('成员角色仅支持 admin/member')
        target = ImService.get_member(conv_id, int(target_id))
        if not target or target.role == 'owner':
            raise ValueError('目标成员不存在或角色不可修改')
        target.role = role
        action = '设为群管理员' if role == 'admin' else '取消群管理员'
        ImService.create_message(
            conv, None, '系统', 'system',
            f'{_display_name(user)} 将 {_display_name(User.query.get(int(target_id)))} {action}'
        )
        return target

    @staticmethod
    def mute_group_member(conv_id, user, target_id, data):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        actor = ImService._assert_group_manager(conv, user)
        target = ImService.get_member(conv_id, int(target_id))
        ImService._assert_manageable_target(actor, target)
        if data.get('unmute') is True or data.get('muted') is False:
            target.admin_muted = False
            target.mute_until = None
            action = f'{_display_name(user)} 解除了 {_display_name(User.query.get(int(target_id)))} 的禁言'
        elif data.get('permanent') is True:
            target.admin_muted = True
            target.mute_until = None
            action = f'{_display_name(user)} 将 {_display_name(User.query.get(int(target_id)))} 永久禁言'
        else:
            try:
                minutes = int(data.get('minutes') or 0)
            except (TypeError, ValueError):
                minutes = 0
            if minutes < 1 or minutes > 43200:
                raise ValueError('限时禁言时长须为 1~43200 分钟')
            target.admin_muted = False
            target.mute_until = datetime.utcnow() + timedelta(minutes=minutes)
            action = f'{_display_name(user)} 将 {_display_name(User.query.get(int(target_id)))} 禁言 {minutes} 分钟'
        ImService.create_message(conv, None, '系统', 'system', action)
        return target

    @staticmethod
    def add_group_members(conv_id, user, user_ids):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        ImService._assert_group_manager(conv, user)
        existing = set(ImService.member_ids(conv_id))
        added = []
        for uid in [int(i) for i in (user_ids or []) if str(i).isdigit()]:
            if uid in existing:
                continue
            target = User.query.filter_by(id=uid, is_active=True).first()
            if not target:
                continue
            if not can_access_user(user, target, 'contact'):
                raise PermissionError(f'{_display_name(target)} 不在您的通讯录可见范围内，无法拉入群聊')
            db.session.add(ImConversationMember(conversation_id=conv_id, user_id=uid, role='member'))
            added.append(target)
        if added:
            names = '、'.join(_display_name(u) for u in added)
            ImService.create_message(
                conv, None, '系统', 'system', f'{_display_name(user)} 邀请 {names} 加入了群聊'
            )
        else:
            db.session.commit()
        return added

    @staticmethod
    def remove_group_member(conv_id, user, target_id):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        if int(target_id) == user.id:
            raise ValueError('退出群聊请使用退群操作')
        actor = ImService._assert_group_manager(conv, user)
        member = ImService.get_member(conv_id, int(target_id))
        ImService._assert_manageable_target(actor, member)
        if member:
            db.session.delete(member)
            ImService.create_message(
                conv, None, '系统', 'system',
                f'{_display_name(user)} 将 {_display_name(User.query.get(int(target_id)))} 移出了群聊'
            )
        return True

    @staticmethod
    def transfer_group_owner(conv_id, user, target_id):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        if conv.owner_id != user.id:
            raise PermissionError('只有群主可以转让群聊')
        if not str(target_id or '').isdigit():
            raise ValueError('请选择其他有效群成员')
        target = ImService.get_member(conv_id, int(target_id))
        if not target or target.user_id == user.id:
            raise ValueError('请选择其他有效群成员')
        old_owner = ImService.get_member(conv_id, user.id)
        old_owner.role = 'member'
        target.role = 'owner'
        conv.owner_id = target.user_id
        ImService.create_message(
            conv, None, '系统', 'system',
            f'{_display_name(user)} 将群主转让给 {_display_name(User.query.get(target.user_id))}'
        )
        return conv

    @staticmethod
    def disband_group(conv_id, user):
        conv = ImConversation.query.get(conv_id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在')
        if conv.owner_id != user.id:
            raise PermissionError('只有群主可以解散群聊')
        message_ids = db.session.query(ImMessage.id).filter(
            ImMessage.conversation_id == conv_id
        )
        ImMessageHidden.query.filter(ImMessageHidden.message_id.in_(message_ids)).delete(
            synchronize_session=False
        )
        ImMessage.query.filter_by(conversation_id=conv_id).delete(synchronize_session=False)
        ImConversationMember.query.filter_by(conversation_id=conv_id).delete(synchronize_session=False)
        ImGroupBot.query.filter_by(conversation_id=conv_id).delete(synchronize_session=False)
        db.session.delete(conv)
        db.session.commit()
        return True

    @staticmethod
    def leave_group(conv_id, user, transfer_to=None):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        if conv.owner_id == user.id:
            if not transfer_to:
                # 群主未转让直接退出，按约定立即解散群聊。
                ImService.disband_group(conv_id, user)
                return {'left': True, 'disbanded': True}
            ImService.transfer_group_owner(conv_id, user, int(transfer_to))
        member = ImService.get_member(conv_id, user.id)
        if member:
            db.session.delete(member)
            ImService.create_message(
                conv, None, '系统', 'system', f'{_display_name(user)} 退出了群聊'
            )
        return {'left': True, 'disbanded': False}

    @staticmethod
    def update_group_announcement(conv_id, user, data):
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise ValueError('群聊不存在或无权访问')
        ImService._assert_group_manager(conv, user)
        content = (data.get('content') or '').strip()
        if len(content) > 5000:
            raise ValueError('群公告不能超过 5000 字')
        conv.announcement = content
        conv.announcement_pinned = bool(data.get('is_pinned')) and bool(content)
        conv.announcement_at = datetime.utcnow()
        conv.announcement_by = user.id
        action = '更新了群公告' if content else '清空了群公告'
        if conv.announcement_pinned:
            action += '并置顶'
        ImService.create_message(conv, None, '系统', 'system', f'{_display_name(user)} {action}')
        return conv

    @staticmethod
    def delete_conversation_for_user(conv_id, user):
        """私聊会话左滑删除：仅对当前用户隐藏，并清除此前全部消息对其的可见性。"""
        conv = ImConversation.query.get(conv_id)
        if not conv:
            raise ValueError('会话不存在')
        member = ImService.get_member(conv_id, user.id)
        if not member:
            raise PermissionError('无权操作该会话')
        if conv.type != 'private':
            raise ValueError('仅支持删除私聊会话')
        latest_id = db.session.query(func.max(ImMessage.id)).filter(
            ImMessage.conversation_id == conv_id
        ).scalar() or 0
        member.cleared_before_id = max(member.cleared_before_id or 0, latest_id)
        member.last_read_message_id = max(member.last_read_message_id or 0, latest_id)
        member.is_hidden = True
        db.session.commit()
        return True

    @staticmethod
    def delete_message_for_user(message_id, user):
        msg = ImMessage.query.get(message_id)
        if not msg or not ImService.get_member(msg.conversation_id, user.id):
            raise PermissionError('消息不存在或无权操作')
        hidden = ImMessageHidden.query.filter_by(message_id=message_id, user_id=user.id).first()
        if not hidden:
            db.session.add(ImMessageHidden(message_id=message_id, user_id=user.id))
            db.session.commit()
        return True

    @staticmethod
    def permanently_delete_message(message_id, user):
        msg = ImMessage.query.get(message_id)
        if not msg:
            raise ValueError('消息不存在')
        conv = ImConversation.query.get(msg.conversation_id)
        if not conv or conv.type != 'group':
            raise ValueError('仅支持物理删除群聊消息')
        if not user.is_admin() and conv.owner_id != user.id:
            raise PermissionError('只有系统超级管理员或群主可以彻底删除群消息')
        ImMessageHidden.query.filter_by(message_id=message_id).delete(synchronize_session=False)
        db.session.delete(msg)
        db.session.flush()
        latest = ImMessage.query.filter_by(conversation_id=conv.id).order_by(ImMessage.id.desc()).first()
        conv.last_message_id = latest.id if latest else 0
        conv.last_message_at = latest.created_at if latest else datetime.utcnow()
        db.session.commit()
        return True

    @staticmethod
    def cleanup_expired_messages(retention_days=None):
        """按管理员配置的聊天记录保留天数清理过期消息。返回清理条数。"""
        if retention_days is None:
            retention_days = get_system_int('im_message_retention_days', 0)
        try:
            days = int(retention_days or 0)
        except (TypeError, ValueError):
            days = 0
        if days <= 0:
            return 0
        cutoff = datetime.utcnow() - timedelta(days=days)
        old_ids = [
            row[0] for row in db.session.query(ImMessage.id).filter(
                ImMessage.created_at < cutoff
            ).all()
        ]
        if not old_ids:
            return 0
        conv_ids = {
            row[0] for row in db.session.query(ImMessage.conversation_id).filter(
                ImMessage.id.in_(old_ids)
            ).distinct().all()
        }
        chunk_size = 500
        for i in range(0, len(old_ids), chunk_size):
            chunk = old_ids[i:i + chunk_size]
            ImMessageHidden.query.filter(
                ImMessageHidden.message_id.in_(chunk)
            ).delete(synchronize_session=False)
            ImMessage.query.filter(
                ImMessage.id.in_(chunk)
            ).delete(synchronize_session=False)
        for conv_id in conv_ids:
            conv = ImConversation.query.get(conv_id)
            if not conv:
                continue
            latest = ImMessage.query.filter_by(
                conversation_id=conv_id
            ).order_by(ImMessage.id.desc()).first()
            conv.last_message_id = latest.id if latest else 0
            conv.last_message_at = latest.created_at if latest else datetime.utcnow()
        db.session.commit()
        return len(old_ids)

    # ------------------------------------------------------------------
    # 群 AI 机器人
    # ------------------------------------------------------------------
    @staticmethod
    def save_group_bot(conv_id, user, data):
        if not user.is_admin():
            raise PermissionError('只有系统超级管理员可以配置群 AI 机器人')
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise PermissionError('只能在您所在的群聊中配置 AI 机器人')
        name = (data.get('name') or 'AI 助手').strip()[:120]
        if not name:
            raise ValueError('机器人名称不能为空')
        try:
            probability = int(data.get('proactive_probability', 20))
            cooldown = int(data.get('cooldown_minutes', 10))
        except (TypeError, ValueError):
            raise ValueError('主动发言概率和冷却时间必须为整数')
        if probability < 0 or probability > 100:
            raise ValueError('主动发言概率须为 0~100')
        if cooldown < 0 or cooldown > 1440:
            raise ValueError('冷却时间须为 0~1440 分钟')
        bot = ImGroupBot.query.filter_by(conversation_id=conv_id).first()
        if not bot:
            bot = ImGroupBot(conversation_id=conv_id, created_by=user.id)
            db.session.add(bot)
        bot.name = name
        bot.avatar = (data.get('avatar') or '').strip()[:255]
        bot.personality = (data.get('personality') or '').strip()[:500]
        bot.speaking_style = (data.get('speaking_style') or '').strip()[:500]
        bot.proactive_enabled = bool(data.get('proactive_enabled'))
        bot.proactive_probability = probability
        bot.cooldown_minutes = cooldown

        # 能力配置：内置工具 / Skills / MCP 服务（均为勾选列表，未勾选即不启用）
        from app.services.ai_service import AI_TOOLS
        from app.models.mcp_server import McpServer
        from app.models.ai_skill import AiSkill

        def _raw_list(value):
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except (TypeError, ValueError):
                    value = []
            return value if isinstance(value, (list, tuple, set)) else []

        known_tool_names = {t.get('function', {}).get('name') for t in AI_TOOLS}
        enabled_tools = sorted({str(t) for t in _raw_list(data.get('enabled_tools')) if str(t) in known_tool_names})

        def _clean_ids(value):
            result = []
            for item in _raw_list(value):
                try:
                    result.append(int(item))
                except (TypeError, ValueError):
                    continue
            return sorted(set(result))

        mcp_ids = _clean_ids(data.get('mcp_server_ids'))
        if mcp_ids:
            mcp_ids = sorted(s.id for s in McpServer.query.filter(McpServer.id.in_(mcp_ids)).all())
        skill_ids = _clean_ids(data.get('skill_ids'))
        if skill_ids:
            skill_ids = sorted(s.id for s in AiSkill.query.filter(AiSkill.id.in_(skill_ids)).all())

        bot.set_enabled_tools(enabled_tools)
        bot.set_mcp_server_ids(mcp_ids)
        bot.set_skill_ids(skill_ids)

        # 固定模型：留空则保持系统模型路由策略；指定时校验模型存在且启用
        raw_model_id = data.get('model_config_id')
        if raw_model_id in (None, '', 0, '0'):
            bot.model_config_id = None
        else:
            try:
                model_config_id = int(raw_model_id)
            except (TypeError, ValueError):
                raise ValueError('指定模型不合法')
            from app.models.ai_config import AiConfig
            model_cfg = AiConfig.query.get(model_config_id)
            if not model_cfg or not model_cfg.is_active:
                raise ValueError('指定的模型不存在或未启用')
            bot.model_config_id = model_config_id

        db.session.commit()
        return bot

    @staticmethod
    def remove_group_bot(conv_id, user):
        if not user.is_admin():
            raise PermissionError('只有系统超级管理员可以移除群 AI 机器人')
        conv = ImService.get_conversation_for_user(conv_id, user.id)
        if not conv or conv.type != 'group':
            raise PermissionError('只能管理您所在群聊的 AI 机器人')
        bot = ImGroupBot.query.filter_by(conversation_id=conv_id).first()
        if bot:
            db.session.delete(bot)
            db.session.commit()
        return True

    @staticmethod
    def maybe_trigger_ai_bot(conv_id, msg):
        content = (msg.content or '').strip()
        if msg.msg_type != 'text' or not msg.sender_id:
            return False
        conv = ImConversation.query.get(conv_id)
        if not conv or conv.type != 'group':
            return False
        bot = ImGroupBot.query.filter_by(conversation_id=conv_id).first()
        if not bot:
            return False
        if not get_system_flag('im_ai_bot_enabled', True):
            return False
        lowered = content.lower()
        direct = '@ai' in lowered or f'@{(bot.name or "").lower()}' in lowered
        now = datetime.utcnow()
        if not direct:
            if not bot.proactive_enabled or not bot.proactive_probability:
                return False
            if bot.last_replied_at and now - bot.last_replied_at < timedelta(minutes=bot.cooldown_minutes or 0):
                return False
            if random.random() * 100 >= bot.proactive_probability:
                return False
        # 先占用冷却时间，避免连续消息并发触发多次主动回复。
        bot.last_replied_at = now
        app = current_app._get_current_object()
        # commit 会过期 ORM 实例属性，必须在 commit 前提取所有后台线程需要的原始值，
        # 避免后台线程访问请求线程绑定的 Session 触发并发操作异常。
        trigger_msg_id = msg.id
        trigger_sender_id = msg.sender_id
        trigger_sender_name = msg.sender_name or ''
        bot_id = bot.id
        db.session.commit()

        def _worker():
            try:
                with app.app_context():
                    from app.services.ai_service import AiService
                    bot_config = ImGroupBot.query.get(bot_id)
                    conv = ImConversation.query.get(conv_id)
                    if not conv or not bot_config:
                        return
                    rows = ImMessage.query.filter(
                        ImMessage.conversation_id == conv_id,
                        ImMessage.is_recalled == False,  # noqa: E712
                        ImMessage.msg_type.in_(['text', 'ai', 'system']),
                    ).order_by(ImMessage.id.desc()).limit(16).all()
                    rows.reverse()
                    lines = []
                    for r in rows:
                        if r.id == trigger_msg_id or r.msg_type == 'system':
                            continue
                        speaker = r.sender_name or (bot_config.name if r.msg_type == 'ai' else '成员')
                        lines.append(f'{speaker}: {(r.content or "").strip()[:600]}')
                    member_rows = ImConversationMember.query.filter_by(conversation_id=conv_id).all()
                    member_names = [
                        m.nickname or _display_name(User.query.get(m.user_id))
                        for m in member_rows if m.user_id != trigger_sender_id
                    ]
                    prompt = (
                        f'你是企业内部 IM 群聊中的 AI 机器人，名字是“{bot_config.name}”。\n'
                        f'性格特征：{bot_config.personality or "友善、乐于助人、可靠"}\n'
                        f'说话风格：{bot_config.speaking_style or "简洁自然、使用中文"}\n'
                        '直接输出要发送到群里的内容，不要描述动作，不要复述这些设定。\n'
                        '如适合提醒某位成员，可在回复中写 @成员显示名；可用成员：'
                        + '、'.join(member_names)[:1500] + '\n'
                        + ('以下是最近的聊天上下文：\n' + '\n'.join(lines)[:5000] + '\n\n' if lines else '')
                        + f'最新消息（{trigger_sender_name}）：{content}\n'
                    )
                    # 注入机器人勾选的 Skills
                    skill_ids = bot_config.get_skill_ids()
                    if skill_ids:
                        from app.models.ai_skill import AiSkill
                        selected_skills = AiSkill.query.filter(
                            AiSkill.id.in_(skill_ids), AiSkill.is_active == True  # noqa: E712
                        ).all()
                        if selected_skills:
                            skill_lines = ['\n## 你已掌握的技能']
                            for skill in selected_skills:
                                line = f'- {skill.name}' + (f'（{skill.category}）' if skill.category else '') \
                                       + f': {skill.description or ""}'
                                if skill.content:
                                    content_text = skill.content if isinstance(skill.content, str) else str(skill.content)
                                    if len(content_text) > 1000:
                                        content_text = content_text[:1000] + '...'
                                    line += f'\n    {content_text}'
                                skill_lines.append(line)
                            prompt += '\n'.join(skill_lines) + '\n'

                    # 构造机器人勾选的能力工具：内置工具 + 已授予的 MCP 工具
                    from app.services.ai_service import AI_TOOLS
                    enabled_names = set(bot_config.get_enabled_tools() or [])
                    mcp_ids = bot_config.get_mcp_server_ids() or []
                    tools = [t for t in AI_TOOLS if t.get('function', {}).get('name') in enabled_names]
                    if mcp_ids:
                        from app.services.mcp_service import McpService
                        tools += McpService.get_mcp_tools_for_server_ids(mcp_ids)
                    if tools:
                        prompt += (
                            '\n你可以调用已授权的工具来完成任务：需要查询数据、执行导出/查询/系统任务、'
                            '创建工单或调用外部 MCP 工具时，先调用工具获取真实结果，再基于结果用自然语言回复；'
                            '不要编造工具结果。\n'
                        )

                    if not direct:
                        prompt += (
                            '\n这是主动参与话题的机会。只有当你能补充有价值的信息、调节气氛或回应话题时才发言；'
                            '如果没有必要，请只输出 SKIP。发言保持简短，避免打断别人。'
                        )

                    # 指定固定模型时仅使用该模型；未指定或模型不可用时走系统模型路由
                    override_configs = None
                    if bot_config.model_config_id:
                        from app.models.ai_config import AiConfig
                        fixed_cfg = AiConfig.query.get(bot_config.model_config_id)
                        if fixed_cfg and fixed_cfg.is_active:
                            override_configs = [fixed_cfg]
                        else:
                            try:
                                app.logger.warning(
                                    'IM 群机器人指定模型不可用（id=%s），回退系统模型路由',
                                    bot_config.model_config_id,
                                )
                            except Exception:  # noqa: BLE001
                                pass

                    reply = ''
                    if tools:
                        messages = [{'role': 'user', 'content': prompt}]
                        max_rounds = 6
                        for _ in range(max_rounds):
                            response = AiService.chat_with_failover(
                                messages, use_tools=True, tools=tools,
                                override_configs=override_configs,
                            )
                            content_text = response.get('content') or ''
                            tool_calls = response.get('tool_calls') or []
                            if not tool_calls:
                                reply = content_text
                                break
                            messages.append({
                                'role': 'assistant', 'content': content_text, 'tool_calls': tool_calls,
                            })
                            for tc in tool_calls:
                                func = tc.get('function') or {}
                                func_name = func.get('name') or ''
                                func_args = func.get('arguments') or ''
                                try:
                                    tool_result = AiService.execute_tool_call(
                                        func_name, func_args, trigger_sender_id,
                                        agent_id=None, allowed_mcp_server_ids=mcp_ids,
                                    )
                                except Exception as tool_exc:  # noqa: BLE001
                                    tool_result = {'error': f'工具执行失败: {tool_exc}'}
                                result_text = json.dumps(tool_result, ensure_ascii=False, default=str)
                                if len(result_text) > 6000:
                                    result_text = result_text[:6000] + '...(已截断)'
                                messages.append({
                                    'role': 'tool',
                                    'tool_call_id': tc.get('id') or '',
                                    'content': result_text,
                                })
                        if not reply:
                            result = AiService.chat_with_failover(
                                messages, use_tools=False, override_configs=override_configs
                            )
                            reply = result[0] if isinstance(result, (list, tuple)) else str(result)
                    else:
                        result = AiService.chat_with_failover(
                            [{'role': 'user', 'content': prompt}], use_tools=False,
                            override_configs=override_configs,
                        )
                        reply = result[0] if isinstance(result, (list, tuple)) else str(result)
                    reply = (reply or '').strip()
                    if not reply or reply.upper() == 'SKIP' or reply.startswith('SKIP\n'):
                        return
                    fresh_conv = ImConversation.query.get(conv_id)
                    ImService.create_message(
                        fresh_conv, None, bot_config.name, 'ai', reply[:8000],
                        {
                            'trigger_message_id': trigger_msg_id,
                            'asked_by': trigger_sender_name,
                            'bot_id': bot_config.id,
                            'bot_avatar': bot_config.avatar or '',
                            'proactive': not direct,
                        },
                    )
            except Exception as exc:  # noqa: BLE001
                try:
                    app.logger.warning('IM @AI 回复失败: %s', exc)
                except Exception:  # noqa: BLE001
                    pass

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return True
