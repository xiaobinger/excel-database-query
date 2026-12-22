from flask import Blueprint, request, jsonify
from app import db
from app.models.role import Role
from app.models.user import User
from app.utils.auth import admin_required
from app.services.org_scope_service import SCOPES

role_bp = Blueprint('roles', __name__, url_prefix='/api/roles')

_SCOPE_FIELDS = ('contact_scope', 'share_scope', 'plaza_scope')


def _validate_scopes(data):
    """校验范围字段取值，返回错误信息或 None。"""
    for field in _SCOPE_FIELDS:
        if field in data and data[field] not in SCOPES:
            return f'{field} 取值非法，仅支持 department/company/all'
    return None


@role_bp.route('', methods=['GET'])
@admin_required
def get_roles():
    roles = Role.query.order_by(Role.created_at.desc()).all()
    return jsonify({
        'success': True,
        'data': [r.to_dict() for r in roles],
        'total': len(roles),
    })


@role_bp.route('', methods=['POST'])
@admin_required
def create_role():
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'Request data is empty'}), 400

    name = data.get('name', '')
    if not name:
        return jsonify({'success': False, 'message': 'Role name is required'}), 400

    existing = Role.query.filter_by(name=name).first()
    if existing:
        return jsonify({'success': False, 'message': 'Role name already exists'}), 400

    scope_err = _validate_scopes(data)
    if scope_err:
        return jsonify({'success': False, 'message': scope_err}), 400

    try:
        role = Role(
            name=name,
            description=data.get('description', ''),
            is_admin=data.get('is_admin', False),
            contact_scope=data.get('contact_scope', 'all'),
            share_scope=data.get('share_scope', 'all'),
            plaza_scope=data.get('plaza_scope', 'all'),
        )

        if 'menu_permissions' in data:
            role.set_menu_permissions(data['menu_permissions'])
        if 'button_permissions' in data:
            role.set_button_permissions(data['button_permissions'])
        if 'agent_permissions' in data:
            role.set_agent_permissions(data['agent_permissions'])
        if 'can_switch_agent' in data:
            role.can_switch_agent = data['can_switch_agent']
        if 'can_switch_model' in data:
            role.can_switch_model = data['can_switch_model']
        if 'model_permissions' in data:
            role.set_model_permissions(data['model_permissions'])
        if 'widget_permissions' in data:
            role.set_widget_permissions(data['widget_permissions'])

        db.session.add(role)
        db.session.commit()

        return jsonify({'success': True, 'data': role.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@role_bp.route('/<int:role_id>', methods=['PUT'])
@admin_required
def update_role(role_id):
    role = Role.query.get(role_id)
    if not role:
        return jsonify({'success': False, 'message': 'Role not found'}), 404

    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'Request data is empty'}), 400

    scope_err = _validate_scopes(data)
    if scope_err:
        return jsonify({'success': False, 'message': scope_err}), 400

    try:
        if 'name' in data:
            new_name = data['name']
            existing = Role.query.filter(Role.name == new_name, Role.id != role_id).first()
            if existing:
                return jsonify({'success': False, 'message': 'Role name already exists'}), 400
            role.name = new_name

        if 'description' in data:
            role.description = data['description']

        if 'is_admin' in data:
            role.is_admin = data['is_admin']

        if 'menu_permissions' in data:
            role.set_menu_permissions(data['menu_permissions'])

        if 'button_permissions' in data:
            role.set_button_permissions(data['button_permissions'])

        if 'agent_permissions' in data:
            role.set_agent_permissions(data['agent_permissions'])

        if 'can_switch_agent' in data:
            role.can_switch_agent = data['can_switch_agent']

        if 'can_switch_model' in data:
            role.can_switch_model = data['can_switch_model']

        if 'model_permissions' in data:
            role.set_model_permissions(data['model_permissions'])

        if 'widget_permissions' in data:
            role.set_widget_permissions(data['widget_permissions'])

        for field in _SCOPE_FIELDS:
            if field in data:
                setattr(role, field, data[field])

        db.session.commit()

        return jsonify({'success': True, 'data': role.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@role_bp.route('/<int:role_id>', methods=['DELETE'])
@admin_required
def delete_role(role_id):
    role = Role.query.get(role_id)
    if not role:
        return jsonify({'success': False, 'message': 'Role not found'}), 404

    user_count = User.query.filter_by(role_id=role_id).count()
    if user_count > 0:
        return jsonify({
            'success': False,
            'message': f'Cannot delete role with {user_count} associated user(s). Please reassign users first.'
        }), 400

    try:
        db.session.delete(role)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Role deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@role_bp.route('/batch-delete', methods=['POST'])
@admin_required
def batch_delete_roles():
    data = request.get_json()
    if not data or 'ids' not in data:
        return jsonify({'success': False, 'message': '请提供要删除的ID列表'}), 400

    ids = data.get('ids', [])
    if not isinstance(ids, list) or not ids:
        return jsonify({'success': False, 'message': 'ids必须是非空列表'}), 400

    deleted_count = 0
    for role_id in ids:
        role = Role.query.get(role_id)
        if role:
            user_count = User.query.filter_by(role_id=role_id).count()
            if user_count == 0:
                db.session.delete(role)
                deleted_count += 1

    try:
        db.session.commit()
        return jsonify({'success': True, 'message': f'成功删除{deleted_count}个角色', 'deleted_count': deleted_count})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@role_bp.route('/all', methods=['DELETE'])
@admin_required
def delete_all_roles():
    try:
        roles = Role.query.all()
        deleted_count = 0
        for role in roles:
            user_count = User.query.filter_by(role_id=role.id).count()
            if user_count == 0:
                db.session.delete(role)
                deleted_count += 1
        db.session.commit()
        return jsonify({'success': True, 'message': f'成功删除{deleted_count}个角色', 'deleted_count': deleted_count})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400
