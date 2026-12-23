"""内部 IM 路由：/api/im/*"""
import json
import os
import time
import uuid
from datetime import datetime

from flask import Blueprint, request, jsonify, g, current_app, Response, stream_with_context, send_from_directory

from app import db
from app.models.im import ImConversation, ImConversationMember, ImMessage, ImPresence
from app.models.user import User
from app.services.chat_share_service import (
    get_im_settings, assert_can_use_im, can_view_share,
)
from app.models.chat_share import ChatShare
from app.services.im_service import ImService, _serialize_user_brief
from app.utils.auth import login_required

im_bp = Blueprint('im', __name__)

IM_FILE_EXTS = {
    'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'csv', 'md', 'json',
    'zip', 'rar', '7z', 'tar', 'gz',
    'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg',
    'mp3', 'wav', 'm4a', 'aac', 'ogg', 'webm', 'flac', 'amr', 'mp4', 'mov',
}
IM_VOICE_EXTS = {'webm', 'ogg', 'mp3', 'wav', 'm4a', 'mp4', 'aac', 'amr'}
IM_MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def _err(message, status=400):
    return jsonify({'success': False, 'message': message}), status


@im_bp.route('/upload', methods=['POST'])
@login_required
def im_upload_file():
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    upload_type = (request.form.get('type') or 'file').strip().lower()
    file = request.files.get('file')
    if not file or not file.filename:
        return _err('请选择要上传的文件')
    original_name = os.path.basename(file.filename)
    ext = os.path.splitext(original_name)[1].lower().lstrip('.')
    allowed = IM_VOICE_EXTS if upload_type == 'voice' else IM_FILE_EXTS
    if not ext or ext not in allowed:
        return _err('不支持的文件类型')
    blob = file.stream.read(IM_MAX_UPLOAD_BYTES + 1)
    if not blob:
        return _err('文件内容为空')
    if len(blob) > IM_MAX_UPLOAD_BYTES:
        return _err('文件大小不能超过 20MB')
    month = datetime.now().strftime('%Y%m')
    filename = f'{uuid.uuid4().hex}.{ext}'
    root = os.path.join(current_app.config['UPLOAD_FOLDER'], 'im')
    target_dir = os.path.join(root, month)
    os.makedirs(target_dir, exist_ok=True)
    with open(os.path.join(target_dir, filename), 'wb') as fh:
        fh.write(blob)
    return jsonify({
        'success': True,
        'data': {
            'url': f'/api/im/files/{month}/{filename}',
            'name': original_name,
            'size': len(blob),
            'ext': ext,
            'mime': (file.mimetype or '')[:100],
            'type': upload_type,
        },
    })


@im_bp.route('/files/<path:filename>', methods=['GET'])
@login_required
def im_serve_file(filename):
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    root = os.path.realpath(os.path.join(current_app.config['UPLOAD_FOLDER'], 'im'))
    target = os.path.realpath(os.path.join(root, filename))
    if not target.startswith(root + os.sep) or not os.path.isfile(target):
        return _err('文件不存在', 404)
    as_attachment = request.args.get('download') == '1'
    return send_from_directory(root, filename, as_attachment=as_attachment)


@im_bp.route('/settings', methods=['GET'])
@login_required
def im_settings():
    return jsonify({'success': True, 'data': get_im_settings(g.user)})


@im_bp.route('/contacts', methods=['GET'])
@login_required
def im_contacts():
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    q = request.args.get('q', '')
    return jsonify({'success': True, 'data': ImService.contacts(g.user, q)})


@im_bp.route('/contacts/<int:contact_id>/star', methods=['POST'])
@login_required
def im_star_contact(contact_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        starred = ImService.toggle_star(g.user.id, contact_id, data.get('starred'))
        return jsonify({'success': True, 'data': {'starred': starred}})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations', methods=['GET'])
@login_required
def im_conversations():
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    return jsonify({'success': True, 'data': ImService.list_conversations(g.user.id)})


@im_bp.route('/conversations/private', methods=['POST'])
@login_required
def im_open_private():
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        peer_id = data.get('user_id')
        if not str(peer_id).isdigit():
            return _err('无效的联系人')
        peer = User.query.filter_by(id=int(peer_id), is_active=True).first()
        if not peer:
            return _err('联系人不存在或已停用')
        if peer.id == g.user.id:
            return _err('不能与自己创建会话')
        from app.services.org_scope_service import can_access_user
        if not can_access_user(g.user, peer, 'contact'):
            return _err('该联系人不在您的通讯录可见范围内', 403)
        conv = ImService.get_or_create_private(g.user.id, peer.id)
        data = ImService.serialize_conversation(conv, g.user)
        return jsonify({'success': True, 'data': data})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/group', methods=['POST'])
@login_required
def im_create_group():
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        conv = ImService.create_group(g.user.id, data.get('name'), data.get('member_ids'))
        return jsonify({'success': True, 'data': ImService.serialize_conversation(conv, g.user)})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>', methods=['PUT'])
@login_required
def im_update_conversation(conv_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        conv = ImService.update_conversation(conv_id, g.user, data)
        if not conv:
            return _err('会话不存在', 404)
        return jsonify({'success': True, 'data': ImService.serialize_conversation(conv, g.user)})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/leave', methods=['POST'])
@login_required
def im_leave_group(conv_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        result = ImService.leave_group(conv_id, g.user, data.get('transfer_to'))
        return jsonify({'success': True, 'data': result})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>', methods=['DELETE'])
@login_required
def im_disband_group(conv_id):
    try:
        assert_can_use_im(g.user)
        conv = ImService.get_conversation_for_user(conv_id, g.user.id)
        if conv and conv.type == 'private':
            ImService.delete_conversation_for_user(conv_id, g.user)
        else:
            ImService.disband_group(conv_id, g.user)
        return jsonify({'success': True})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/owner', methods=['PUT'])
@login_required
def im_transfer_group_owner(conv_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        conv = ImService.transfer_group_owner(conv_id, g.user, data.get('target_id'))
        return jsonify({'success': True, 'data': ImService.serialize_conversation(conv, g.user)})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/announcement', methods=['PUT'])
@login_required
def im_update_announcement(conv_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        conv = ImService.update_group_announcement(conv_id, g.user, data)
        return jsonify({'success': True, 'data': ImService.serialize_conversation(conv, g.user)})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/bot', methods=['PUT', 'DELETE'])
@login_required
def im_group_bot(conv_id):
    try:
        assert_can_use_im(g.user)
        if request.method == 'DELETE':
            ImService.remove_group_bot(conv_id, g.user)
            return jsonify({'success': True})
        bot = ImService.save_group_bot(conv_id, g.user, request.get_json(silent=True) or {})
        return jsonify({'success': True, 'data': bot.to_dict()})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/members', methods=['POST'])
@login_required
def im_add_group_members(conv_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        added = ImService.add_group_members(conv_id, g.user, data.get('user_ids'))
        return jsonify({
            'success': True,
            'data': [_serialize_user_brief(u) for u in added],
        })
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/members/<int:target_id>/role', methods=['PUT'])
@login_required
def im_set_group_member_role(conv_id, target_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        ImService.set_group_member_role(conv_id, g.user, target_id, data.get('role'))
        conv = ImConversation.query.get(conv_id)
        return jsonify({'success': True, 'data': ImService.serialize_conversation(conv, g.user)})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/members/<int:target_id>/mute', methods=['POST'])
@login_required
def im_mute_group_member(conv_id, target_id):
    try:
        assert_can_use_im(g.user)
        ImService.mute_group_member(conv_id, g.user, target_id, request.get_json(silent=True) or {})
        conv = ImConversation.query.get(conv_id)
        return jsonify({'success': True, 'data': ImService.serialize_conversation(conv, g.user)})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/members/<int:target_id>', methods=['DELETE'])
@login_required
def im_remove_group_member(conv_id, target_id):
    try:
        assert_can_use_im(g.user)
        ImService.remove_group_member(conv_id, g.user, target_id)
        return jsonify({'success': True})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/conversations/<int:conv_id>/messages', methods=['GET'])
@login_required
def im_messages(conv_id):
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    conv = ImService.get_conversation_for_user(conv_id, g.user.id)
    if not conv:
        return _err('会话不存在或无权访问', 404)
    member = ImService.get_member(conv_id, g.user.id)
    cleared_before = (member.cleared_before_id or 0) if member else 0
    limit = min(max(int(request.args.get('limit', 30) or 30), 1), 100)
    query = ImService._visible_messages_query(g.user.id).filter(
        ImMessage.conversation_id == conv_id,
        ImMessage.id > cleared_before,
    )
    before_id = request.args.get('before_id')
    if before_id and str(before_id).isdigit():
        query = query.filter(ImMessage.id < int(before_id))
    rows = query.order_by(ImMessage.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()
    return jsonify({
        'success': True,
        'data': {
            'conversation': ImService.serialize_conversation(conv, g.user),
            'messages': ImService.serialize_messages(rows, g.user.id),
            'has_more': has_more,
        },
    })


@im_bp.route('/conversations/<int:conv_id>/messages', methods=['POST'])
@login_required
def im_send_message(conv_id):
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    conv = ImService.get_conversation_for_user(conv_id, g.user.id)
    if not conv:
        return _err('会话不存在或无权访问', 404)
    if conv.type == 'system':
        return _err('系统通知会话不支持发送消息')
    try:
        ImService.assert_can_speak(conv, g.user.id)
    except PermissionError as exc:
        return _err(str(exc), 403)
    data = request.get_json(silent=True) or {}
    msg_type = data.get('msg_type') or 'text'
    if msg_type not in ('text', 'share', 'forward_bundle', 'file', 'voice'):
        return _err('不支持的消息类型')
    content = (data.get('content') or '').strip()
    payload = data.get('payload') or {}
    if msg_type == 'text':
        if not content:
            return _err('消息内容不能为空')
        if len(content) > 8000:
            return _err('消息内容过长')
        payload = {}
    elif msg_type == 'file':
        url = str(payload.get('url') or '').strip()
        if not url.startswith('/api/im/files/'):
            return _err('文件地址无效')
        name = str(payload.get('name') or '文件')[:200]
        payload = {
            'url': url,
            'name': name,
            'size': int(payload.get('size') or 0),
            'ext': str(payload.get('ext') or '')[:20],
            'mime': str(payload.get('mime') or '')[:100],
        }
        if not content:
            content = f'[文件] {name}'
    elif msg_type == 'voice':
        url = str(payload.get('url') or '').strip()
        if not url.startswith('/api/im/files/'):
            return _err('语音地址无效')
        try:
            duration = max(0.0, float(payload.get('duration') or 0))
        except (TypeError, ValueError):
            duration = 0.0
        if duration > 600:
            return _err('语音时长过长')
        payload = {
            'url': url,
            'duration': round(duration, 1),
            'size': int(payload.get('size') or 0),
            'mime': str(payload.get('mime') or '')[:100],
            'name': str(payload.get('name') or 'voice')[:200],
        }
        if not content:
            content = f"[语音] {int(round(duration)) or 1}\""
    elif msg_type == 'share':
        share_id = payload.get('share_id')
        share = ChatShare.query.get(int(share_id)) if str(share_id).isdigit() else None
        if not share or not can_view_share(share, g.user):
            return _err('分享内容不存在或无权转发')
        if share.is_revoked():
            return _err('分享已撤回')
        if not content:
            content = f'[分享] {share.source_title}'
    elif msg_type == 'forward_bundle':
        messages = payload.get('messages') or []
        if not messages:
            return _err('合并转发内容为空')
        if not content:
            content = f'[合并转发] {len(messages)} 条消息'
    burn_seconds = data.get('burn_seconds')
    if burn_seconds not in (None, '', 0, '0'):
        try:
            burn_seconds = int(burn_seconds)
        except (TypeError, ValueError):
            return _err('阅后即焚时间无效')
        if burn_seconds < 1 or burn_seconds > 2592000:
            return _err('阅后即焚展示时间须为 1 秒至 30 天')
    else:
        burn_seconds = None
    sender = g.user
    sender_member = ImService.get_member(conv.id, sender.id)
    sender_name = (sender_member.nickname if sender_member and conv.type == 'group' else '') or sender.display_name or sender.username
    msg = ImService.create_message(
        conv, sender.id, sender_name, msg_type, content, payload,
        client_uuid=data.get('client_uuid'), burn_seconds=burn_seconds,
    )
    if msg_type == 'text':
        ImService.maybe_trigger_ai_bot(conv.id, msg)
    # 发送者自动已读该会话
    try:
        ImService.mark_read(conv.id, sender.id, msg.id)
    except Exception:  # noqa: BLE001
        pass
    return jsonify({'success': True, 'data': ImService.serialize_messages([msg], sender.id)[0]})


@im_bp.route('/conversations/<int:conv_id>/read', methods=['POST'])
@login_required
def im_mark_read(conv_id):
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        last_id = ImService.mark_read(conv_id, g.user.id, data.get('last_message_id'))
        return jsonify({'success': True, 'data': {'last_read_message_id': last_id}})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/messages/<int:message_id>/recall', methods=['POST'])
@login_required
def im_recall_message(message_id):
    try:
        assert_can_use_im(g.user)
        msg = ImService.recall_message(message_id, g.user)
        return jsonify({'success': True, 'data': ImService.serialize_messages([msg], g.user.id)[0]})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/messages/<int:message_id>', methods=['DELETE'])
@login_required
def im_delete_message(message_id):
    try:
        assert_can_use_im(g.user)
        if request.args.get('permanent') == '1':
            ImService.permanently_delete_message(message_id, g.user)
        else:
            ImService.delete_message_for_user(message_id, g.user)
        return jsonify({'success': True})
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/messages/forward', methods=['POST'])
@login_required
def im_forward_messages():
    try:
        assert_can_use_im(g.user)
        data = request.get_json(silent=True) or {}
        results = ImService.forward_messages(
            g.user,
            data.get('message_ids'),
            data.get('recipient_ids'),
            data.get('conversation_ids'),
        )
        return jsonify({
            'success': True,
            'data': [
                {'conversation_id': cid, 'message': ImService.serialize_messages([msg], g.user.id)[0]}
                for cid, msg in results
            ],
        })
    except ValueError as exc:
        return _err(str(exc))
    except PermissionError as exc:
        return _err(str(exc), 403)


@im_bp.route('/poll', methods=['GET'])
@login_required
def im_poll():
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    after_id = request.args.get('after_message_id', '0')
    active_conv = request.args.get('active_conversation_id')
    init = request.args.get('init', '0') in ('1', 'true', 'yes')
    result = ImService.poll(g.user.id, after_id, active_conv, init=init)
    return jsonify({'success': True, 'data': result})


@im_bp.route('/search', methods=['GET'])
@login_required
def im_search():
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    q = request.args.get('q', '')
    return jsonify({'success': True, 'data': ImService.search_messages(g.user.id, q)})


@im_bp.route('/stream', methods=['GET'])
@login_required
def im_stream():
    """SSE 实时通道：服务端短轮询数据库推送增量；客户端断开或超时后重连，失败可回退到 /poll。"""
    try:
        assert_can_use_im(g.user)
    except PermissionError as exc:
        return _err(str(exc), 403)
    user_id = g.user.id
    try:
        after_id = int(request.args.get('after_message_id', '0') or 0)
    except (TypeError, ValueError):
        after_id = 0
    active_conv = request.args.get('active_conversation_id')
    app = current_app._get_current_object()

    def generate():
        cursor = after_id
        first = True
        started = time.time()
        last_push = started
        last_conv_refresh = 0.0
        last_conv_sig = None
        try:
            while time.time() - started < 55:
                now = time.time()
                need_conv = first or (now - last_conv_refresh >= 3)
                result = ImService.poll(
                    user_id, cursor, active_conv, init=first,
                    include_conversations=need_conv,
                )
                first = False
                cursor = result.get('cursor', cursor)
                messages = result.get('messages') or []
                conversations = result.get('conversations') or []
                unread_total = result.get('unread_total', 0)
                if need_conv:
                    last_conv_refresh = time.time()
                elif messages:
                    # 轻量轮询发现新消息时补拉会话列表，前端需要更新会话预览/未读
                    conversations = ImService.list_conversations(user_id)
                    unread_total = sum(c.get('unread_count') or 0 for c in conversations)
                    last_conv_refresh = time.time()
                conv_sig = None
                if conversations or need_conv:
                    conv_sig = json.dumps(conversations, sort_keys=True, ensure_ascii=False, default=str)
                conv_changed = conv_sig is not None and conv_sig != last_conv_sig
                # 每轮及时释放数据库会话/连接，避免长连接占用连接和旧事务快照看不到新消息
                try:
                    db.session.remove()
                except Exception:  # noqa: BLE001
                    pass
                if messages:
                    payload = {
                        'type': 'messages',
                        'messages': messages,
                        'cursor': cursor,
                        'has_more': result.get('has_more', False),
                        'conversations': conversations,
                        'unread_total': unread_total,
                    }
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                    if conv_sig is not None:
                        last_conv_sig = conv_sig
                    last_push = time.time()
                    continue
                if conv_changed:
                    payload = {
                        'type': 'update',
                        'messages': [],
                        'cursor': cursor,
                        'conversations': conversations,
                        'unread_total': unread_total,
                    }
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                    last_conv_sig = conv_sig
                    last_push = time.time()
                    continue
                now = time.time()
                if now - last_push >= 3:
                    # 使用 JSON 心跳而非注释行：浏览器 EventSource 才能感知连接存活，
                    # 若被中间代理缓冲，前端可据此触发轮询兜底。
                    payload = {
                        'type': 'ping',
                        'cursor': cursor,
                        'unread_total': unread_total,
                    }
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                    last_push = now
                time.sleep(1.0)
            yield "event: reconnect\ndata: {}\n\n"
        except GeneratorExit:
            pass
        except Exception as exc:  # noqa: BLE001
            try:
                app.logger.warning('IM SSE 异常: %s', exc)
            except Exception:  # noqa: BLE001
                pass
            yield "event: error\ndata: {}\n\n"
        finally:
            try:
                db.session.remove()
            except Exception:  # noqa: BLE001
                pass

    headers = {
        'Content-Type': 'text/event-stream; charset=utf-8',
        'Cache-Control': 'no-cache, no-store, no-transform',
        'X-Accel-Buffering': 'no',
        'Connection': 'keep-alive',
    }
    return Response(stream_with_context(generate()), headers=headers, mimetype='text/event-stream')
