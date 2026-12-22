"""组织架构（公司/部门）管理路由，仅管理员可用。"""
from flask import Blueprint, request, jsonify
from app import db
from app.models.organization import Company, Department
from app.models.user import User
from app.utils.auth import admin_required
from app.utils.operation_logger import log_operation

org_bp = Blueprint('org', __name__, url_prefix='/api/org')


# ------------------------- 公司 -------------------------

@org_bp.route('/companies', methods=['GET'])
@admin_required
def list_companies():
    include_departments = request.args.get('include_departments', '1') != '0'
    companies = Company.query.order_by(Company.sort_order.asc(), Company.id.asc()).all()

    data = []
    for c in companies:
        item = c.to_dict(include_departments=include_departments)
        item['user_count'] = User.query.filter(User.company_id == c.id).count()
        if include_departments:
            for d in item.get('departments', []):
                d['user_count'] = User.query.filter(User.department_id == d['id']).count()
        data.append(item)

    return jsonify({'success': True, 'data': data, 'total': len(data)})


@org_bp.route('/companies', methods=['POST'])
@admin_required
def create_company():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'message': '公司名称不能为空'}), 400
    if Company.query.filter_by(name=name).first():
        return jsonify({'success': False, 'message': '公司名称已存在'}), 400

    try:
        company = Company(
            name=name,
            description=data.get('description', ''),
            sort_order=data.get('sort_order', 0) or 0,
            is_active=data.get('is_active', True),
        )
        db.session.add(company)
        db.session.commit()
        log_operation('create', 'company', company.id, f'创建公司: {company.name}')
        return jsonify({'success': True, 'data': company.to_dict(include_departments=True)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@org_bp.route('/companies/<int:company_id>', methods=['PUT'])
@admin_required
def update_company(company_id):
    company = Company.query.get(company_id)
    if not company:
        return jsonify({'success': False, 'message': '公司不存在'}), 404

    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if 'name' in data:
        if not name:
            return jsonify({'success': False, 'message': '公司名称不能为空'}), 400
        existing = Company.query.filter(Company.name == name, Company.id != company_id).first()
        if existing:
            return jsonify({'success': False, 'message': '公司名称已存在'}), 400
        company.name = name

    if 'description' in data:
        company.description = data['description']
    if 'sort_order' in data:
        company.sort_order = data['sort_order'] or 0
    if 'is_active' in data:
        company.is_active = data['is_active']

    try:
        db.session.commit()
        log_operation('update', 'company', company.id, f'更新公司: {company.name}')
        return jsonify({'success': True, 'data': company.to_dict(include_departments=True)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@org_bp.route('/companies/<int:company_id>', methods=['DELETE'])
@admin_required
def delete_company(company_id):
    company = Company.query.get(company_id)
    if not company:
        return jsonify({'success': False, 'message': '公司不存在'}), 404

    dept_count = Department.query.filter_by(company_id=company_id).count()
    if dept_count:
        return jsonify({'success': False, 'message': f'该公司下还有 {dept_count} 个部门，请先删除或迁移部门'}), 400
    user_count = User.query.filter_by(company_id=company_id).count()
    if user_count:
        return jsonify({'success': False, 'message': f'该公司下还有 {user_count} 名用户，请先调整用户归属'}), 400

    try:
        db.session.delete(company)
        db.session.commit()
        log_operation('delete', 'company', company_id, f'删除公司: {company.name}')
        return jsonify({'success': True, 'message': '公司已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


# ------------------------- 部门 -------------------------

@org_bp.route('/departments', methods=['GET'])
@admin_required
def list_departments():
    company_id = request.args.get('company_id', type=int)
    query = Department.query
    if company_id:
        query = query.filter(Department.company_id == company_id)
    depts = query.order_by(Department.sort_order.asc(), Department.id.asc()).all()
    data = []
    for d in depts:
        item = d.to_dict(include_company=True)
        item['user_count'] = User.query.filter(User.department_id == d.id).count()
        data.append(item)
    return jsonify({'success': True, 'data': data, 'total': len(data)})


@org_bp.route('/departments', methods=['POST'])
@admin_required
def create_department():
    data = request.get_json() or {}
    company_id = data.get('company_id')
    name = (data.get('name') or '').strip()
    if not company_id:
        return jsonify({'success': False, 'message': '请选择所属公司'}), 400
    if not name:
        return jsonify({'success': False, 'message': '部门名称不能为空'}), 400
    if not Company.query.get(company_id):
        return jsonify({'success': False, 'message': '所属公司不存在'}), 400
    if Department.query.filter_by(company_id=company_id, name=name).first():
        return jsonify({'success': False, 'message': '该公司下已存在同名部门'}), 400

    try:
        dept = Department(
            company_id=company_id,
            name=name,
            description=data.get('description', ''),
            sort_order=data.get('sort_order', 0) or 0,
            is_active=data.get('is_active', True),
        )
        db.session.add(dept)
        db.session.commit()
        log_operation('create', 'department', dept.id, f'创建部门: {dept.name}')
        return jsonify({'success': True, 'data': dept.to_dict(include_company=True)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@org_bp.route('/departments/<int:dept_id>', methods=['PUT'])
@admin_required
def update_department(dept_id):
    dept = Department.query.get(dept_id)
    if not dept:
        return jsonify({'success': False, 'message': '部门不存在'}), 404

    data = request.get_json() or {}
    new_company_id = data.get('company_id', dept.company_id)
    new_name = (data.get('name') or '').strip() if 'name' in data else dept.name

    if not new_name:
        return jsonify({'success': False, 'message': '部门名称不能为空'}), 400
    if not Company.query.get(new_company_id):
        return jsonify({'success': False, 'message': '所属公司不存在'}), 400
    existing = Department.query.filter(
        Department.company_id == new_company_id,
        Department.name == new_name,
        Department.id != dept_id,
    ).first()
    if existing:
        return jsonify({'success': False, 'message': '该公司下已存在同名部门'}), 400

    company_changed = new_company_id != dept.company_id
    dept.company_id = new_company_id
    dept.name = new_name
    if 'description' in data:
        dept.description = data['description']
    if 'sort_order' in data:
        dept.sort_order = data['sort_order'] or 0
    if 'is_active' in data:
        dept.is_active = data['is_active']

    try:
        # 部门变更所属公司时，同步该部门下用户的公司归属
        if company_changed:
            User.query.filter_by(department_id=dept_id).update({'company_id': new_company_id})
        db.session.commit()
        log_operation('update', 'department', dept.id, f'更新部门: {dept.name}')
        return jsonify({'success': True, 'data': dept.to_dict(include_company=True)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400


@org_bp.route('/departments/<int:dept_id>', methods=['DELETE'])
@admin_required
def delete_department(dept_id):
    dept = Department.query.get(dept_id)
    if not dept:
        return jsonify({'success': False, 'message': '部门不存在'}), 404

    user_count = User.query.filter_by(department_id=dept_id).count()
    if user_count:
        return jsonify({'success': False, 'message': f'该部门下还有 {user_count} 名用户，请先调整用户归属'}), 400

    try:
        db.session.delete(dept)
        db.session.commit()
        log_operation('delete', 'department', dept_id, f'删除部门: {dept.name}')
        return jsonify({'success': True, 'message': '部门已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400
