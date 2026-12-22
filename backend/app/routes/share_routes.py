"""会话分享、外链、广场与分享管理路由。"""
import json
from datetime import datetime

from flask import Blueprint, request, jsonify, g

from app import db
from app.models.chat_share import (
    ChatShare, ChatShareDelivery, ChatShareImageLog, ChatShareExternalLog,
)
from app.models.im import ImConversation, ImMessage
from app.models.user import User
from app.services import chat_share_service as svc
from app.utils.auth import login_required, admin_required

share_bp = Blueprint('share', __name__)
public_share_bp = Blueprint('public_share', __name__, url_prefix='/api/public/share')


def _err(message, status=400):
    return jsonify({'success': False, 'message': message}), status


def _client_ip():
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr or ''


def _options_from_body(data):
    opts = data.get('options') if isinstance(data.get('options'), dict) else {}
    return {
        'include_tools': bool(opts.get('include_tools', False)),
        'include_thinking': bool(opts.get('include_thinking', False)),
        'redact': bool(opts.get('redact', True)),
        'ai_summary': bool(opts.get('ai_summary', False)),
    }


def _external_meta(share):
    if not share.external_enabled or not share.external_token:
        return None
    expired = bool(share.external_expires_at and share.external_expires_at < datetime.utcnow())
    exhausted = bool(share.external_max_views and (share.external_views or 0) >= share.external_max_views)
    return {
        'enabled': True,
        'token': share.external_token,
        'expires_at': svc.beijing_isoformat(share.external_expires_at),
        'requires_password': bool(share.external_password_hash),
        'max_views': share.external_max_views or 0,
        'views': share.external_views or 0,
        'expired': expired or exhausted,
    }


# ---------------------------------------------------------------------------
# 分享创建
# ---------------------------------------------------------------------------
@share_bp.route('/api/ai/chats/<int:chat_id>/share/preview', methods=['POST'])
@login_required
def preview_share(chat_id):
    try:
        svc.assert_can_share(g.user)
        data = request.get_json(silent=True) or {}
        scope = data.get('scope') or 'session'
        options = _options_from_body(data)
        chat = svc.get_chat_for_user(chat_id, g.user, allow_admin=False)
        chat, messages = svc.load_share_messages(chat_id, scope, data.get('message_ids'))
        snapshot, hits, char_count = svc.build_snapshot(chat, messages, options)
        return jsonify({
            'success': True,
            'data': {
                'snapshot': snapshot,
                'sensitive_hits': hits,
                'char_count': char_count,
                'block_count': len(snapshot.get('blocks', [])),
                'source_title': snapshot.get('source_title', ''),
            },
        })
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/ai/chats/<int:chat_id>/share', methods=['POST'])
@login_required
def create_share(chat_id):
    try:
        svc.assert_can_share(g.user)
        data = request.get_json(silent=True) or {}
        scope = data.get('scope') or 'session'
        options = _options_from_body(data)
        recipient_ids = data.get('recipient_ids') or []
        conversation_ids = data.get('conversation_ids') or []
        note = data.get('note') or ''
        settings = svc.get_im_settings(g.user)
        total_targets = len(set(recipient_ids)) + len(set(conversation_ids))
        if total_targets > settings['max_recipients']:
            return _err(f"一次最多分享给 {settings['max_recipients']} 个对象")
        if (recipient_ids or conversation_ids) and not settings['can_use_im']:
            return _err('无权使用内部消息功能，无法分享给内部同事', 403)
        share, snapshot, hits = svc.create_share(chat_id, g.user, scope, data.get('message_ids'), options)
        db.session.flush()
        results = []
        if recipient_ids or conversation_ids:
            results = svc.deliver_share(share, recipient_ids, conversation_ids, note)
        else:
            db.session.commit()
        deliveries = [
            {'conversation_id': cid, 'message_id': msg.id} for cid, msg in results
        ]
        data = share.to_dict()
        data['deliveries'] = deliveries
        data['sensitive_hit_count'] = len(hits)
        data['redacted'] = bool(options.get('redact', True))
        return jsonify({'success': True, 'data': data})
    except ValueError as exc:
        db.session.rollback()
        return _err(str(exc))
    except PermissionError as exc:
        db.session.rollback()
        return _err(str(exc), 403)


@share_bp.route('/api/ai/chats/<int:chat_id>/share/summary', methods=['POST'])
@login_required
def generate_summary(chat_id):
    try:
        svc.assert_can_share(g.user)
        data = request.get_json(silent=True) or {}
        scope = data.get('scope') or 'session'
        options = _options_from_body(data)
        chat = svc.get_chat_for_user(chat_id, g.user, allow_admin=False)
        chat, messages = svc.load_share_messages(chat_id, scope, data.get('message_ids'))
        snapshot, _, _ = svc.build_snapshot(chat, messages, options)
        summary = svc.generate_ai_summary(snapshot, snapshot.get('source_title', ''))
        return jsonify({'success': True, 'data': {'summary': summary}})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


# ---------------------------------------------------------------------------
# 分享查看 / 撤回 / 转存 / 图片审计
# ---------------------------------------------------------------------------
@share_bp.route('/api/shares/<int:share_id>', methods=['GET'])
@login_required
def get_share(share_id):
    try:
        share = svc.get_share_for_viewer(share_id, g.user, increment_view=True)
        settings = svc.get_im_settings(g.user)
        data = share.to_dict(include_snapshot=True)
        data['is_owner'] = share.sharer_id == g.user.id
        data['can_fork'] = bool(settings['can_share'])
        data['can_image_export'] = bool(settings['can_image_export'])
        data['sensitive_hits'] = share.get_sensitive_hits()
        data['options'] = share.get_options()
        data['external'] = _external_meta(share)
        data['deliveries'] = [
            {
                'recipient_id': d.recipient_id,
                'target_conversation_id': d.target_conversation_id,
                'created_at': svc.beijing_isoformat(d.created_at),
            }
            for d in ChatShareDelivery.query.filter_by(share_id=share.id).all()
        ]
        return jsonify({'success': True, 'data': data})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/shares/<int:share_id>/revoke', methods=['POST'])
@login_required
def revoke_share(share_id):
    try:
        share = svc.revoke_share(share_id, g.user)
        return jsonify({'success': True, 'data': share.to_dict()})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/shares/<int:share_id>/fork', methods=['POST'])
@login_required
def fork_share(share_id):
    try:
        chat = svc.fork_share(share_id, g.user)
        return jsonify({'success': True, 'data': {'chat_id': chat.id, 'title': chat.title}})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/shares/<int:share_id>/image-log', methods=['POST'])
@login_required
def share_image_log(share_id):
    try:
        data = request.get_json(silent=True) or {}
        log = svc.log_image_export(
            share_id, g.user,
            pages=data.get('pages', 1),
            redacted=bool(data.get('redacted', True)),
            template=data.get('template') or 'card',
            ip_address=_client_ip(),
            user_agent=request.headers.get('User-Agent', ''),
        )
        return jsonify({
            'success': True,
            'data': {
                'id': log.id,
                'trace_code': log.trace_code,
                'created_at': svc.beijing_isoformat(log.created_at),
            },
        })
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


# ---------------------------------------------------------------------------
# 外部临时链接
# ---------------------------------------------------------------------------
@share_bp.route('/api/shares/<int:share_id>/external-link', methods=['POST'])
@login_required
def create_external_link(share_id):
    try:
        data = request.get_json(silent=True) or {}
        share = svc.create_external_link(
            share_id, g.user,
            password=data.get('password') or '',
            expire_days=data.get('expire_days', 7),
            max_views=data.get('max_views', 0),
        )
        return jsonify({
            'success': True,
            'data': {
                'token': share.external_token,
                'path': f'/share/{share.external_token}',
                'requires_password': bool(share.external_password_hash),
                'expires_at': svc.beijing_isoformat(share.external_expires_at),
                'max_views': share.external_max_views or 0,
                'views': share.external_views or 0,
            },
        })
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/shares/<int:share_id>/external-link', methods=['DELETE'])
@login_required
def delete_external_link(share_id):
    try:
        svc.disable_external_link(share_id, g.user)
        return jsonify({'success': True})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


# ---------------------------------------------------------------------------
# 广场
# ---------------------------------------------------------------------------
@share_bp.route('/api/shares/<int:share_id>/plaza', methods=['POST'])
@login_required
def submit_plaza(share_id):
    try:
        data = request.get_json(silent=True) or {}
        share = svc.submit_share_to_plaza(
            share_id, g.user, data.get('title') or '', data.get('description') or ''
        )
        return jsonify({'success': True, 'data': share.to_dict()})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/shares/<int:share_id>/plaza', methods=['DELETE'])
@login_required
def withdraw_plaza(share_id):
    try:
        share = svc.withdraw_share_from_plaza(share_id, g.user)
        return jsonify({'success': True, 'data': share.to_dict()})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@share_bp.route('/api/plaza', methods=['GET'])
@login_required
def plaza_list():
    try:
        page = max(1, int(request.args.get('page', 1) or 1))
        per_page = min(max(int(request.args.get('per_page', 20) or 20), 1), 50)
        q = (request.args.get('q') or '').strip()
        query = ChatShare.query.filter(
            ChatShare.is_plaza == True,  # noqa: E712
            ChatShare.plaza_status == 'approved',
            ChatShare.revoked_at.is_(None),
        )
        # 按查看者角色配置的会话广场可见范围过滤
        from app.services.org_scope_service import filter_plaza_shares
        query = filter_plaza_shares(query, g.user)
        if q:
            like = f'%{q}%'
            query = query.filter(db.or_(
                ChatShare.plaza_title.ilike(like),
                ChatShare.plaza_description.ilike(like),
                ChatShare.source_title.ilike(like),
            ))
        total = query.count()
        rows = query.order_by(ChatShare.plaza_reviewed_at.desc(), ChatShare.id.desc()).offset(
            (page - 1) * per_page
        ).limit(per_page).all()
        user_ids = list({r.sharer_id for r in rows})
        users = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}
        items = []
        for share in rows:
            sharer = users.get(share.sharer_id)
            items.append({
                'id': share.id,
                'share_token': share.share_token,
                'title': share.plaza_title or share.source_title or 'AI 对话分享',
                'description': share.plaza_description or '',
                'ai_summary': share.ai_summary or '',
                'sharer_name': (sharer.display_name or sharer.username) if sharer else '未知用户',
                'sharer_company': (sharer.company.name if sharer and sharer.company else ''),
                'sharer_department': (sharer.department.name if sharer and sharer.department else ''),
                'block_count': share.block_count or 0,
                'view_count': share.view_count or 0,
                'fork_count': share.fork_count or 0,
                'created_at': svc.beijing_isoformat(share.created_at),
                'reviewed_at': svc.beijing_isoformat(share.plaza_reviewed_at),
            })
        return jsonify({
            'success': True,
            'data': {'items': items, 'total': total, 'page': page, 'per_page': per_page},
        })
    except (TypeError, ValueError) as exc:
        return _err(str(exc))


# ---------------------------------------------------------------------------
# 管理员：分享记录 / 审计 / 广场审核
# ---------------------------------------------------------------------------
@share_bp.route('/api/ai/admin/shares', methods=['GET'])
@admin_required
def admin_shares():
    page = max(1, int(request.args.get('page', 1) or 1))
    per_page = min(max(int(request.args.get('per_page', 20) or 20), 1), 100)
    q = (request.args.get('q') or '').strip()
    plaza_status = request.args.get('plaza_status') or ''
    sharer_id = request.args.get('sharer_id') or ''
    query = ChatShare.query
    if q:
        like = f'%{q}%'
        query = query.filter(db.or_(
            ChatShare.source_title.ilike(like),
            ChatShare.plaza_title.ilike(like),
            ChatShare.share_token.ilike(like),
        ))
    if plaza_status:
        query = query.filter(ChatShare.plaza_status == plaza_status)
    if sharer_id and str(sharer_id).isdigit():
        query = query.filter(ChatShare.sharer_id == int(sharer_id))
    total = query.count()
    rows = query.order_by(ChatShare.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    user_ids = list({r.sharer_id for r in rows})
    users = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}
    share_ids = [r.id for r in rows]
    img_counts = {}
    if share_ids:
        img_counts = dict(db.session.query(
            ChatShareImageLog.share_id, db.func.count(ChatShareImageLog.id)
        ).filter(ChatShareImageLog.share_id.in_(share_ids)).group_by(ChatShareImageLog.share_id).all())
        delivery_counts = dict(db.session.query(
            ChatShareDelivery.share_id, db.func.count(ChatShareDelivery.id)
        ).filter(ChatShareDelivery.share_id.in_(share_ids)).group_by(ChatShareDelivery.share_id).all())
    else:
        delivery_counts = {}
    items = []
    for share in rows:
        item = share.to_dict()
        sharer = users.get(share.sharer_id)
        item['sharer_name'] = (sharer.display_name or sharer.username) if sharer else item.get('sharer_name')
        item['image_export_count'] = img_counts.get(share.id, 0)
        item['delivery_count'] = delivery_counts.get(share.id, 0)
        items.append(item)
    return jsonify({
        'success': True,
        'data': {'items': items, 'total': total, 'page': page, 'per_page': per_page},
    })


@share_bp.route('/api/ai/admin/shares/<int:share_id>/detail', methods=['GET'])
@admin_required
def admin_share_detail(share_id):
    share = ChatShare.query.get(share_id)
    if not share:
        return _err('分享不存在', 404)
    users = {u.id: u for u in User.query.filter(
        User.id.in_(list({share.sharer_id} | {
            l.user_id for l in ChatShareImageLog.query.filter_by(share_id=share_id).all()
        }))
    ).all()}
    image_logs = ChatShareImageLog.query.filter_by(share_id=share_id).order_by(
        ChatShareImageLog.id.desc()
    ).limit(100).all()
    external_logs = ChatShareExternalLog.query.filter_by(share_id=share_id).order_by(
        ChatShareExternalLog.id.desc()
    ).limit(100).all()
    data = share.to_dict(include_snapshot=False, include_internal=True)
    data['sensitive_hits'] = share.get_sensitive_hits()
    data['image_logs'] = [
        {
            'id': log.id,
            'user_id': log.user_id,
            'user_name': (users[log.user_id].display_name or users[log.user_id].username)
            if log.user_id in users else '',
            'pages': log.pages,
            'redacted': log.redacted,
            'template': log.template,
            'trace_code': log.trace_code,
            'ip_address': log.ip_address,
            'created_at': svc.beijing_isoformat(log.created_at),
        }
        for log in image_logs
    ]
    data['external_logs'] = [
        {
            'id': log.id,
            'action': log.action,
            'ip_address': log.ip_address,
            'user_agent': log.user_agent,
            'created_at': svc.beijing_isoformat(log.created_at),
        }
        for log in external_logs
    ]
    return jsonify({'success': True, 'data': data})


@share_bp.route('/api/ai/admin/plaza/pending', methods=['GET'])
@admin_required
def admin_plaza_pending():
    rows = ChatShare.query.filter(
        ChatShare.is_plaza == True,  # noqa: E712
        ChatShare.plaza_status == 'pending',
        ChatShare.revoked_at.is_(None),
    ).order_by(ChatShare.id.desc()).limit(100).all()
    return jsonify({'success': True, 'data': [r.to_dict() for r in rows]})


@share_bp.route('/api/ai/admin/plaza/<int:share_id>/review', methods=['POST'])
@admin_required
def admin_plaza_review(share_id):
    try:
        data = request.get_json(silent=True) or {}
        share = svc.review_plaza_share(
            share_id, g.user, data.get('status') or '', data.get('reason') or ''
        )
        return jsonify({'success': True, 'data': share.to_dict()})
    except ValueError as exc:
        return _err(str(exc))


@share_bp.route('/api/ai/admin/share-audits/image', methods=['GET'])
@admin_required
def admin_image_audits():
    page = max(1, int(request.args.get('page', 1) or 1))
    per_page = min(max(int(request.args.get('per_page', 20) or 20), 1), 100)
    query = ChatShareImageLog.query
    total = query.count()
    rows = query.order_by(ChatShareImageLog.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    share_ids = list({r.share_id for r in rows})
    user_ids = list({r.user_id for r in rows})
    shares = {s.id: s for s in ChatShare.query.filter(ChatShare.id.in_(share_ids)).all()} if share_ids else {}
    users = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()} if user_ids else {}
    items = []
    for log in rows:
        share = shares.get(log.share_id)
        user = users.get(log.user_id)
        items.append({
            'id': log.id,
            'share_id': log.share_id,
            'source_title': share.source_title if share else '',
            'user_id': log.user_id,
            'user_name': (user.display_name or user.username) if user else '',
            'pages': log.pages,
            'redacted': log.redacted,
            'template': log.template,
            'trace_code': log.trace_code,
            'ip_address': log.ip_address,
            'created_at': svc.beijing_isoformat(log.created_at),
        })
    return jsonify({
        'success': True,
        'data': {'items': items, 'total': total, 'page': page, 'per_page': per_page},
    })


# ---------------------------------------------------------------------------
# 公共：外部临时分享链接（无需登录）
# ---------------------------------------------------------------------------
@public_share_bp.route('/<token>', methods=['GET'])
def public_share_meta(token):
    meta = svc.get_external_meta(token)
    if not meta:
        return _err('分享链接不存在或已失效', 404)
    return jsonify({'success': True, 'data': meta})


@public_share_bp.route('/<token>/access', methods=['POST'])
def public_share_access(token):
    data = request.get_json(silent=True) or {}
    result, error = svc.access_external_share(
        token,
        password=data.get('password') or '',
        ip_address=_client_ip(),
        user_agent=request.headers.get('User-Agent', ''),
    )
    if error:
        return _err(error, 403 if '密码' in error else 400)
    return jsonify({'success': True, 'data': result})
