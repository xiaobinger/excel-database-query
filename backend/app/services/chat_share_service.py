"""会话分享服务：快照构建、敏感信息脱敏、内部投递、转存、外链、广场。"""
from datetime import datetime, timedelta
import json
import re
import uuid

from flask import current_app
from werkzeug.security import generate_password_hash, check_password_hash

from app import db
from app.models.ai_chat import AiChat, AiChatMessage
from app.models.chat_share import (
    ChatShare, ChatShareDelivery, ChatShareImageLog, ChatShareExternalLog,
)
from app.models.system_config import SystemConfig
from app.models.user import User
from app.utils.helpers import beijing_isoformat
from app.services.org_scope_service import (
    get_user_scope, can_access_user, can_view_plaza_share,
)

MAX_BLOCKS = 500
MAX_CHARS = 200000
MAX_RECIPIENTS = 50

TOOL_TYPES = {'tool', 'lookup', 'ticket', 'param_confirm', 'smart_query'}

SENSITIVE_PATTERNS = [
    ('idcard', '身份证号', re.compile(r'(?<!\d)\d{17}[\dXx](?!\d)'), (4, 4)),
    ('bankcard', '银行卡号', re.compile(r'(?<!\d)\d{16,19}(?!\d)'), (4, 4)),
    ('phone', '手机号', re.compile(r'(?<!\d)1[3-9]\d{9}(?!\d)'), (3, 4)),
    ('secret', '密钥/密码', re.compile(r'((?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*["\']?)([^\s"\',;]{3,})', re.I), None),
    ('conn', '数据库连接串', re.compile(r'(?:mysql|postgresql|postgres|mongodb|redis|oracle)://[^\s"\'<>]+', re.I), None),
]


# ---------------------------------------------------------------------------
# 配置 / 权限
# ---------------------------------------------------------------------------

def get_system_flag(key, default=True):
    cfg = SystemConfig.query.filter_by(config_key=key).first()
    if not cfg or cfg.config_value is None or cfg.config_value == '':
        return default
    return str(cfg.config_value).strip().lower() in ('1', 'true', 'yes', 'on', 'enabled')


def get_system_int(key, default):
    cfg = SystemConfig.query.filter_by(config_key=key).first()
    if not cfg or cfg.config_value is None or cfg.config_value == '':
        return default
    try:
        return int(cfg.config_value)
    except (TypeError, ValueError):
        return default


def user_has_menu_permission(user, menu_key):
    if user is None:
        return False
    if user.is_admin():
        return True
    role = getattr(user, 'role', None)
    if not role:
        return False
    perms = role.get_menu_permissions() or []
    return menu_key in perms


def user_has_button_permission(user, button_key):
    if user is None:
        return False
    if user.is_admin():
        return True
    role = getattr(user, 'role', None)
    if not role:
        return False
    perms = role.get_button_permissions() or []
    return button_key in perms or '__all__' in perms or 'all' in perms


def user_can_share(user):
    """普通用户默认具备分享能力（需有 AI 助手菜单权限）；也可通过按钮权限 chat_share 单独授权。"""
    if user is None:
        return False
    if user.is_admin():
        return True
    if user_has_button_permission(user, 'chat_share'):
        return True
    return user_has_menu_permission(user, 'ai_chat')


def get_im_settings(user):
    im_enabled = get_system_flag('im_enabled', True)
    share_enabled = get_system_flag('chat_share_enabled', True)
    image_enabled = get_system_flag('im_allow_image_export', True)
    can_share = share_enabled and user_can_share(user)
    can_image = can_share and image_enabled and user_has_button_permission(user, 'chat_image_export')
    can_use_im = im_enabled and user_has_menu_permission(user, 'im')
    return {
        'im_enabled': im_enabled,
        'share_enabled': share_enabled,
        'image_export_enabled': image_enabled,
        'external_share_enabled': get_system_flag('share_external_enabled', True),
        'plaza_enabled': get_system_flag('share_plaza_enabled', True),
        'can_share': can_share,
        'can_image_export': can_image,
        'can_use_im': can_use_im,
        'max_recipients': get_system_int('im_max_recipients', MAX_RECIPIENTS),
        'contact_scope': get_user_scope(user, 'contact'),
        'share_scope': get_user_scope(user, 'share'),
        'plaza_scope': get_user_scope(user, 'plaza'),
        'current_user_id': user.id,
        'current_user_name': user.display_name or user.username,
        'current_user_avatar': user.avatar or '',
        'current_user_is_admin': bool(user.is_admin()),
    }


def assert_can_share(user):
    if not get_system_flag('chat_share_enabled', True):
        raise PermissionError('会话分享功能已关闭')
    if not user_can_share(user):
        raise PermissionError('无会话分享权限，请联系管理员授权')


def assert_can_export_image(user):
    assert_can_share(user)
    if not get_system_flag('im_allow_image_export', True):
        raise PermissionError('图片导出功能已关闭')
    if not user_has_button_permission(user, 'chat_image_export'):
        raise PermissionError('无图片导出权限，请联系管理员授权')


def assert_can_use_im(user):
    if not get_system_flag('im_enabled', True):
        raise PermissionError('内部消息功能已关闭')
    if not user_has_menu_permission(user, 'im'):
        raise PermissionError('无权使用内部消息功能')


# ---------------------------------------------------------------------------
# 敏感检测与脱敏
# ---------------------------------------------------------------------------

def _mask_value(value, keep):
    if not value:
        return value
    if keep is None:
        return '***'
    head, tail = keep
    if len(value) <= head + tail:
        return '*' * len(value)
    return value[:head] + '*' * (len(value) - head - tail) + value[-tail:]


def scan_and_redact(text, do_redact=True):
    """扫描敏感信息，返回 (处理后的文本, 命中列表)。命中列表只包含已打码样本。"""
    if not text:
        return text, []
    result = text
    hits = []
    for type_key, label, pattern, keep in SENSITIVE_PATTERNS:
        def _repl(match):
            if type_key == 'secret':
                sample = _mask_value(match.group(2), None)
                hits.append({'type': type_key, 'label': label, 'sample': f'{match.group(1)[:16]}...{sample}'})
                return match.group(1) + '***'
            raw = match.group(0)
            masked = _mask_value(raw, keep)
            hits.append({'type': type_key, 'label': label, 'sample': masked})
            return masked if do_redact else raw

        result = pattern.sub(_repl, result)
        if len(hits) >= 50:
            break
    return result, hits[:50]


# ---------------------------------------------------------------------------
# 快照构建
# ---------------------------------------------------------------------------

def _parse_metadata(msg):
    meta = getattr(msg, 'msg_metadata', None)
    if not meta:
        return {}
    if isinstance(meta, dict):
        return meta
    try:
        parsed = json.loads(meta)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _normalize_attachments(meta):
    attachments = []
    candidates = []
    for key in ('attachments', 'files', 'file_data', 'file_info'):
        val = meta.get(key)
        if val:
            if isinstance(val, list):
                candidates.extend(val)
            elif isinstance(val, dict):
                candidates.append(val)
    for item in candidates:
        if not isinstance(item, dict):
            continue
        name = item.get('filename') or item.get('file_name') or item.get('name') or ''
        if not name:
            continue
        attachments.append({
            'name': str(name)[:200],
            'rows': item.get('rows') or item.get('row_count') or item.get('total_rows') or 0,
            'columns': item.get('columns') or item.get('col_count') or 0,
            'size': item.get('size') or 0,
            'downloadable': False,
        })
    return attachments


def _summarize_tool(meta, msg_content):
    meta_type = meta.get('_type') or 'tool'
    labels = {
        'tool': '工具调用',
        'lookup': '信息查询',
        'ticket': '工单操作',
        'param_confirm': '参数确认',
        'smart_query': '智能查询',
    }
    label = labels.get(meta_type, '工具调用')
    content = (msg_content or '').strip()
    if not content:
        content = meta.get('_status_text') or meta.get('_error_msg') or ''
    if content:
        content = content[:300]
    else:
        content = '（工具执行详情已省略）'
    return f'[{label}] {content}'


def build_snapshot(chat, messages, options=None):
    """按白名单将消息归一化为不可变快照。

    options: include_tools(bool) / include_thinking(bool) / redact(bool, 默认True)
    """
    options = options or {}
    include_tools = bool(options.get('include_tools', False))
    include_thinking = bool(options.get('include_thinking', False))
    do_redact = bool(options.get('redact', True))

    blocks = []
    all_hits = []
    total_chars = 0

    for msg in messages:
        if msg.role == 'system':
            continue
        meta = _parse_metadata(msg)
        meta_type = meta.get('_type')

        # 思考过程
        if include_thinking:
            thinking = meta.get('_thinking') or meta.get('thinking') or meta.get('reasoning')
            if thinking and str(thinking).strip():
                text, hits = scan_and_redact(str(thinking), do_redact)
                total_chars += len(text)
                all_hits.extend(hits)
                blocks.append({
                    'seq': len(blocks) + 1,
                    'role': msg.role,
                    'kind': 'thinking',
                    'created_at': beijing_isoformat(msg.created_at),
                    'content': text,
                    'attachments': [],
                })

        if meta_type in TOOL_TYPES:
            if not include_tools:
                continue
            text, hits = scan_and_redact(_summarize_tool(meta, msg.content), do_redact)
            total_chars += len(text)
            all_hits.extend(hits)
            blocks.append({
                'seq': len(blocks) + 1,
                'role': msg.role,
                'kind': 'tool',
                'created_at': beijing_isoformat(msg.created_at),
                'content': text,
                'attachments': [],
            })
            continue

        content = msg.content or ''
        attachments = _normalize_attachments(meta)
        if meta_type == 'file' and not content:
            # 用户上传文件的占位消息：仅保留附件元信息
            if not attachments:
                file_data = meta.get('file_data')
                if isinstance(file_data, dict):
                    attachments = _normalize_attachments({'file_data': file_data})
            content = ''
        if not content and not attachments:
            continue

        text, hits = scan_and_redact(content, do_redact)
        for att in attachments:
            att_name, _ = scan_and_redact(att.get('name', ''), do_redact)
            att['name'] = att_name
        total_chars += len(text)
        all_hits.extend(hits)
        blocks.append({
            'seq': len(blocks) + 1,
            'role': msg.role,
            'kind': 'text',
            'created_at': beijing_isoformat(msg.created_at),
            'content': text,
            'attachments': attachments,
        })

        if len(blocks) >= MAX_BLOCKS:
            break

    # 去重敏感命中
    dedup = []
    seen = set()
    for hit in all_hits:
        key = (hit.get('type'), hit.get('sample'))
        if key in seen:
            continue
        seen.add(key)
        dedup.append(hit)
        if len(dedup) >= 30:
            break

    if len(blocks) > MAX_BLOCKS:
        raise ValueError(f'分享内容超出上限（最多 {MAX_BLOCKS} 条消息块）')
    if total_chars > MAX_CHARS:
        raise ValueError(f'分享内容过长（最多 {MAX_CHARS} 字符），请减少选择的消息')

    title = (chat.title or '').strip()
    if not title:
        for m in messages:
            if m.role == 'user' and (m.content or '').strip():
                title = (m.content or '').strip().split('\n')[0][:40]
                break
    title = title or 'AI 对话分享'

    sharer = User.query.get(chat.user_id) if chat.user_id else None
    snapshot = {
        'version': 1,
        'source_title': title[:200],
        'sharer': {
            'id': sharer.id if sharer else None,
            'display_name': (sharer.display_name or sharer.username) if sharer else '',
        },
        'created_at': beijing_isoformat(datetime.utcnow()),
        'options': {
            'include_tools': include_tools,
            'include_thinking': include_thinking,
            'redacted': do_redact,
        },
        'blocks': blocks,
        'sensitive_hits': dedup,
    }
    return snapshot, dedup, total_chars


def generate_ai_summary(snapshot, title=''):
    """调用现有 AI 服务生成简短摘要，失败返回空串。"""
    try:
        from app.services.ai_service import AiService
        blocks = snapshot.get('blocks', [])[:30]
        lines = []
        for b in blocks:
            role = '用户' if b.get('role') == 'user' else 'AI'
            text = (b.get('content') or '').strip().replace('\n', ' ')
            if not text:
                continue
            lines.append(f'{role}: {text[:300]}')
        if not lines:
            return ''
        prompt = (
            '请阅读下面这段用户与 AI 助手的对话，用不超过 80 个字的中文概括核心主题与结论，'
            '不要编造，不要加引号或前缀：\n\n' + '\n'.join(lines)[:6000]
        )
        result = AiService.chat_with_failover([
            {'role': 'user', 'content': prompt}
        ], use_tools=False)
        content = result[0] if isinstance(result, (list, tuple)) else str(result)
        content = (content or '').strip().replace('\n', ' ')
        return content[:300]
    except Exception as exc:  # noqa: BLE001
        current_app.logger.warning('生成AI分享摘要失败: %s', exc)
        return ''


def get_chat_for_user(chat_id, user, allow_admin=True):
    chat = AiChat.query.get(chat_id)
    if not chat or chat.is_deleted:
        raise ValueError('会话不存在或已删除')
    if chat.user_id != user.id and not (allow_admin and user.is_admin()):
        raise PermissionError('无权访问该会话')
    return chat


def load_share_messages(chat_id, scope, message_ids):
    chat = AiChat.query.get(chat_id)
    if not chat:
        raise ValueError('会话不存在')
    query = AiChatMessage.query.filter(
        AiChatMessage.chat_id == chat_id,
        AiChatMessage.role != 'system',
        AiChatMessage.is_deleted == False,  # noqa: E712
    ).order_by(AiChatMessage.id.asc())
    if scope == 'messages':
        ids = [int(i) for i in (message_ids or []) if str(i).isdigit()]
        if not ids:
            raise ValueError('请至少选择一条消息')
        query = query.filter(AiChatMessage.id.in_(ids))
    messages = query.all()
    if not messages:
        raise ValueError('没有可分享的消息')
    return chat, messages


# ---------------------------------------------------------------------------
# 分享创建与查询
# ---------------------------------------------------------------------------

def create_share(chat_id, user, scope='session', message_ids=None, options=None):
    assert_can_share(user)
    chat = get_chat_for_user(chat_id, user, allow_admin=True)
    chat, messages = load_share_messages(chat_id, scope, message_ids)
    snapshot, hits, char_count = build_snapshot(chat, messages, options)

    summary = ''
    if (options or {}).get('ai_summary'):
        summary = generate_ai_summary(snapshot, snapshot.get('source_title', ''))
        snapshot['ai_summary'] = summary

    share = ChatShare(
        share_token=uuid.uuid4().hex,
        sharer_id=user.id,
        source_chat_id=chat.id,
        source_title=snapshot.get('source_title', '')[:200],
        scope='messages' if scope == 'messages' else 'session',
        message_ids=json.dumps([m.id for m in messages]),
        snapshot=json.dumps(snapshot, ensure_ascii=False),
        options=json.dumps(options or {}, ensure_ascii=False),
        sensitive_hits=json.dumps(hits, ensure_ascii=False),
        ai_summary=summary[:500],
        block_count=len(snapshot.get('blocks', [])),
        char_count=char_count,
    )
    db.session.add(share)
    db.session.flush()
    return share, snapshot, hits


def deliver_share(share, recipient_ids=None, conversation_ids=None, note=''):
    """把分享卡片投递到私聊/群聊。返回投递的 (conversation_id, message) 列表。"""
    from app.services.im_service import ImService

    sharer = User.query.get(share.sharer_id)
    sharer_name = (sharer.display_name or sharer.username) if sharer else '未知用户'
    payload_base = {
        'share_id': share.id,
        'share_token': share.share_token,
        'title': share.source_title,
        'summary': share.ai_summary or '',
        'sharer_name': sharer_name,
        'block_count': share.block_count or 0,
        'note': (note or '')[:200],
    }
    card_content = f'[分享] {share.source_title}'
    results = []

    seen_convs = set()

    # 先做范围校验（普通用户仅能分享给角色配置范围内的接收人/群聊）
    valid_recipients = []
    if recipient_ids:
        recipients = User.query.filter(
            User.id.in_(recipient_ids), User.is_active == True  # noqa: E712
        ).all()
        out_of_scope = []
        for recipient in recipients:
            if recipient.id == share.sharer_id:
                continue
            if not user_has_menu_permission(recipient, 'im'):
                continue
            if sharer and not can_access_user(sharer, recipient, 'share'):
                out_of_scope.append(recipient)
                continue
            valid_recipients.append(recipient)
        if out_of_scope:
            names = '、'.join((r.display_name or r.username) for r in out_of_scope)
            raise PermissionError(f'以下接收人不在您的可分享范围内：{names}')

    valid_convs = []
    if conversation_ids:
        for cid in conversation_ids:
            try:
                cid = int(cid)
            except (TypeError, ValueError):
                continue
            conv = ImService.get_conversation_for_user(cid, share.sharer_id)
            if not conv:
                continue
            if sharer:
                if conv.type == 'private':
                    member_ids = ImService.member_ids(cid)
                    peer_id = next((i for i in member_ids if i != share.sharer_id), None)
                    peer = User.query.get(peer_id) if peer_id else None
                    if peer and not can_access_user(sharer, peer, 'share'):
                        raise PermissionError('目标私聊对象不在您的可分享范围内，无法投递')
                elif conv.type == 'group':
                    others = [User.query.get(m) for m in ImService.member_ids(cid)
                              if m != share.sharer_id]
                    blocked = [u for u in others
                               if u and not can_access_user(sharer, u, 'share')]
                    if blocked:
                        names = '、'.join((u.display_name or u.username) for u in blocked)
                        raise PermissionError(f'目标群聊包含可分享范围外的成员（{names}），无法投递')
            valid_convs.append(conv)

    for recipient in valid_recipients:
        conv = ImService.get_or_create_private(share.sharer_id, recipient.id)
        if conv.id in seen_convs:
            continue
        seen_convs.add(conv.id)
        msg = ImService.create_message(
            conv, share.sharer_id, sharer_name, 'share', card_content, dict(payload_base)
        )
        delivery = ChatShareDelivery(
            share_id=share.id, message_id=msg.id,
            recipient_id=recipient.id, target_conversation_id=conv.id,
        )
        db.session.add(delivery)
        results.append((conv.id, msg))

    for conv in valid_convs:
        if conv.id in seen_convs:
            continue
        seen_convs.add(conv.id)
        msg = ImService.create_message(
            conv, share.sharer_id, sharer_name, 'share', card_content, dict(payload_base)
        )
        delivery = ChatShareDelivery(
            share_id=share.id, message_id=msg.id,
            recipient_id=None, target_conversation_id=conv.id,
        )
        db.session.add(delivery)
        results.append((conv.id, msg))

    if not results and not conversation_ids and not recipient_ids:
        pass
    db.session.commit()
    return results


def can_view_share(share, user):
    if not share or not user:
        return False
    if share.sharer_id == user.id:
        return True
    if user.is_admin():
        return True
    delivery = ChatShareDelivery.query.filter_by(
        share_id=share.id, recipient_id=user.id
    ).first()
    if delivery:
        return True
    # 群聊投递：用户在该群聊中即可查看
    group_deliveries = ChatShareDelivery.query.filter_by(
        share_id=share.id, recipient_id=None
    ).all()
    if group_deliveries:
        from app.models.im import ImConversationMember
        conv_ids = [d.target_conversation_id for d in group_deliveries if d.target_conversation_id]
        if conv_ids:
            member = ImConversationMember.query.filter(
                ImConversationMember.user_id == user.id,
                ImConversationMember.conversation_id.in_(conv_ids),
            ).first()
            if member:
                return True
    # 广场已通过的分享：按查看者角色的会话广场可见范围（公司/部门/全部）控制
    if share.is_plaza and share.plaza_status == 'approved':
        return can_view_plaza_share(share, user)
    return False


def get_share_for_viewer(share_id, user, increment_view=True):
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if not can_view_share(share, user):
        raise PermissionError('无权查看该分享')
    if share.is_revoked():
        raise ValueError('分享已被分享者撤回')
    if increment_view:
        share.view_count = (share.view_count or 0) + 1
        db.session.commit()
    return share


def revoke_share(share_id, user):
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if share.sharer_id != user.id:
        raise PermissionError('只有分享者可以撤回分享')
    if share.revoked_at is None:
        share.revoked_at = datetime.utcnow()
        db.session.commit()
    return share


def fork_share(share_id, user):
    """接收者把分享快照转存为自己的新 AI 会话。"""
    assert_can_share(user)
    share = get_share_for_viewer(share_id, user, increment_view=False)
    snapshot = share.get_snapshot() or {}
    blocks = snapshot.get('blocks', [])
    chat = AiChat(
        user_id=user.id,
        title=f"分享：{share.source_title or 'AI 对话'}"[:200],
    )
    db.session.add(chat)
    db.session.flush()
    for block in blocks:
        if block.get('kind') not in ('text', 'tool'):
            continue
        role = block.get('role') if block.get('role') in ('user', 'assistant') else 'assistant'
        content = block.get('content') or ''
        attachments = block.get('attachments') or []
        if attachments:
            names = '、'.join(a.get('name', '') for a in attachments)
            content = (content + f'\n\n[附件] {names}').strip()
        if not content:
            continue
        msg = AiChatMessage(chat_id=chat.id, role=role, content=content)
        db.session.add(msg)
    share.fork_count = (share.fork_count or 0) + 1
    db.session.commit()
    return chat


# ---------------------------------------------------------------------------
# 图片导出审计
# ---------------------------------------------------------------------------

def log_image_export(share_id, user, pages, redacted, template, ip_address='', user_agent=''):
    assert_can_export_image(user)
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if not can_view_share(share, user):
        raise PermissionError('无权导出该分享')
    trace_code = 'S-' + datetime.utcnow().strftime('%Y%m%d') + '-' + uuid.uuid4().hex[:4].upper()
    log = ChatShareImageLog(
        share_id=share.id,
        user_id=user.id,
        pages=max(1, int(pages or 1)),
        redacted=bool(redacted),
        template=(template or 'card')[:30],
        trace_code=trace_code,
        ip_address=(ip_address or '')[:64],
        user_agent=(user_agent or '')[:300],
    )
    db.session.add(log)
    db.session.commit()
    return log


# ---------------------------------------------------------------------------
# 外部临时链接
# ---------------------------------------------------------------------------

def create_external_link(share_id, user, password='', expire_days=7, max_views=0):
    assert_can_share(user)
    if not get_system_flag('share_external_enabled', True):
        raise PermissionError('外部分享链接功能已关闭')
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if share.sharer_id != user.id:
        raise PermissionError('只有分享者可以生成外部链接')
    if share.is_revoked():
        raise ValueError('分享已撤回')
    try:
        expire_days = int(expire_days)
    except (TypeError, ValueError):
        expire_days = 7
    expire_days = max(1, min(expire_days, 30))
    share.external_enabled = True
    share.external_token = share.external_token or uuid.uuid4().hex
    share.external_password_hash = generate_password_hash(password) if password else None
    share.external_expires_at = datetime.utcnow() + timedelta(days=expire_days)
    try:
        share.external_max_views = max(0, int(max_views or 0))
    except (TypeError, ValueError):
        share.external_max_views = 0
    share.external_views = 0
    db.session.commit()
    return share


def disable_external_link(share_id, user):
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if share.sharer_id != user.id and not user.is_admin():
        raise PermissionError('无权操作')
    share.external_enabled = False
    share.external_token = None
    share.external_password_hash = None
    share.external_expires_at = None
    db.session.commit()
    return share


def _external_share_by_token(token):
    if not token:
        return None
    return ChatShare.query.filter_by(external_token=token, external_enabled=True).first()


def get_external_meta(token):
    share = _external_share_by_token(token)
    if not share or share.is_revoked():
        return None
    expired = share.external_expires_at and share.external_expires_at < datetime.utcnow()
    exhausted = share.external_max_views and share.external_views >= share.external_max_views
    return {
        'exists': True,
        'expired': bool(expired or exhausted),
        'requires_password': bool(share.external_password_hash),
        'source_title': share.source_title,
        'sharer_name': (share.to_dict().get('sharer_name') or ''),
        'created_at': beijing_isoformat(share.created_at),
        'expires_at': beijing_isoformat(share.external_expires_at),
    }


def access_external_share(token, password='', ip_address='', user_agent=''):
    share = _external_share_by_token(token)
    if not share or share.is_revoked():
        return None, '分享链接不存在或已失效'
    now = datetime.utcnow()
    if share.external_expires_at and share.external_expires_at < now:
        return None, '分享链接已过期'
    if share.external_max_views and share.external_views >= share.external_max_views:
        return None, '分享链接查看次数已达上限'

    def _log(action):
        db.session.add(ChatShareExternalLog(
            share_id=share.id, action=action,
            ip_address=(ip_address or '')[:64], user_agent=(user_agent or '')[:300],
        ))
        db.session.commit()

    if share.external_password_hash:
        if not password or not check_password_hash(share.external_password_hash, password):
            _log('password_fail')
            return None, '访问密码错误'
    share.external_views = (share.external_views or 0) + 1
    share.view_count = (share.view_count or 0) + 1
    db.session.commit()
    _log('view')
    snapshot = share.get_snapshot() or {}
    meta = {
        'source_title': share.source_title,
        'sharer_name': share.to_dict().get('sharer_name'),
        'created_at': beijing_isoformat(share.created_at),
        'ai_summary': share.ai_summary or '',
    }
    return {'meta': meta, 'snapshot': snapshot}, None


# ---------------------------------------------------------------------------
# 会话广场
# ---------------------------------------------------------------------------

def submit_share_to_plaza(share_id, user, title='', description=''):
    assert_can_share(user)
    if not get_system_flag('share_plaza_enabled', True):
        raise PermissionError('会话广场功能已关闭')
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if share.sharer_id != user.id:
        raise PermissionError('只有分享者可以提交到广场')
    if share.is_revoked():
        raise ValueError('分享已撤回')
    share.is_plaza = True
    share.plaza_status = 'pending'
    share.plaza_title = (title or share.source_title or 'AI 对话分享')[:200]
    share.plaza_description = (description or '')[:500]
    share.plaza_reject_reason = ''
    share.plaza_reviewed_by = None
    share.plaza_reviewed_at = None
    db.session.commit()
    return share


def withdraw_share_from_plaza(share_id, user):
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if share.sharer_id != user.id:
        raise PermissionError('只有分享者可以撤回广场分享')
    share.is_plaza = False
    share.plaza_status = 'none'
    db.session.commit()
    return share


def review_plaza_share(share_id, admin_user, status, reason=''):
    share = ChatShare.query.get(share_id)
    if not share:
        raise ValueError('分享不存在')
    if status not in ('approved', 'rejected'):
        raise ValueError('无效的审核状态')
    share.plaza_status = status
    share.plaza_reject_reason = (reason or '')[:300] if status == 'rejected' else ''
    share.plaza_reviewed_by = admin_user.id
    share.plaza_reviewed_at = datetime.utcnow()
    db.session.commit()
    return share
