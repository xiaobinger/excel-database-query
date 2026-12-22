"""组织架构范围（公司/部门/全部）判定与查询过滤。

角色上通过 contact_scope / share_scope / plaza_scope 三个字段配置细粒度范围：
- department：仅本部门（同公司同部门）
- company：仅本公司
- all：全部用户

管理员不受范围限制。
"""
from app.models.user import User

SCOPES = ('department', 'company', 'all')
DEFAULT_SCOPE = 'all'

# kind -> Role 字段名
_ROLE_FIELD = {
    'contact': 'contact_scope',
    'share': 'share_scope',
    'plaza': 'plaza_scope',
}


def normalize_scope(value, default=DEFAULT_SCOPE):
    """将任意输入规范为合法范围值，非法值回退默认。"""
    if isinstance(value, str):
        v = value.strip().lower()
        if v in SCOPES:
            return v
    return default


def get_user_scope(user, kind='contact'):
    """读取用户（按角色）配置的范围。管理员始终返回 all。"""
    if user is None:
        return DEFAULT_SCOPE
    if user.is_admin():
        return 'all'
    role = getattr(user, 'role', None)
    if not role:
        return DEFAULT_SCOPE
    field = _ROLE_FIELD.get(kind, 'contact_scope')
    return normalize_scope(getattr(role, field, None))


def can_access_user(viewer, target, kind='contact'):
    """判断 viewer 是否可以在指定范围内访问/联系 target。"""
    if viewer is None or target is None:
        return False
    if viewer.id == target.id:
        return True
    if viewer.is_admin():
        return True
    scope = get_user_scope(viewer, kind)
    if scope == 'all':
        return True
    if scope == 'company':
        return bool(viewer.company_id) and viewer.company_id == target.company_id
    if scope == 'department':
        return (bool(viewer.department_id)
                and viewer.department_id == target.department_id
                and (not viewer.company_id or not target.company_id
                     or viewer.company_id == target.company_id))
    return False


def scope_query_filter(query, viewer, kind='contact', user_column=None):
    """按范围对 User 查询追加过滤条件（返回过滤后的 query）。"""
    from app import db

    if viewer is None:
        return query.filter(db.text('1=0'))
    if viewer.is_admin():
        return query
    scope = get_user_scope(viewer, kind)
    if scope == 'all':
        return query
    if scope == 'company':
        if not viewer.company_id:
            return query.filter(User.id == viewer.id)
        return query.filter(User.company_id == viewer.company_id)
    if scope == 'department':
        if not viewer.department_id:
            return query.filter(User.id == viewer.id)
        cond = [User.department_id == viewer.department_id]
        if viewer.company_id:
            cond.append(User.company_id == viewer.company_id)
        return query.filter(*cond)
    return query


def filter_plaza_shares(query, viewer):
    """对会话广场分享查询（ChatShare）按查看者 plaza_scope 过滤。

    query 需为 `db.session.query(ChatShare)` 或 `ChatShare.query`（非 join User 形式），
    这里通过 sharer_id 子查询限定可见分享者集合。
    """
    from app.models.chat_share import ChatShare

    if viewer is None:
        return query.filter(ChatShare.id == -1)
    if viewer.is_admin():
        return query
    scope = get_user_scope(viewer, 'plaza')
    if scope == 'all':
        return query
    if scope == 'company' and viewer.company_id:
        sharer_ids = [row[0] for row in User.query.with_entities(User.id)
                      .filter(User.company_id == viewer.company_id).all()]
    elif scope == 'department' and viewer.department_id:
        q = User.query.with_entities(User.id).filter(User.department_id == viewer.department_id)
        if viewer.company_id:
            q = q.filter(User.company_id == viewer.company_id)
        sharer_ids = [row[0] for row in q.all()]
    else:
        # 范围收紧但查看者未归属公司/部门：仅可见自己的分享
        sharer_ids = [viewer.id]
    if viewer.id not in sharer_ids:
        sharer_ids.append(viewer.id)
    if not sharer_ids:
        return query.filter(ChatShare.id == -1)
    return query.filter(ChatShare.sharer_id.in_(sharer_ids))


def can_view_plaza_share(share, viewer):
    """判断 viewer 是否可查看广场中的某条分享（按 plaza_scope）。"""
    if share is None or viewer is None:
        return False
    if viewer.is_admin():
        return True
    if share.sharer_id == viewer.id:
        return True
    scope = get_user_scope(viewer, 'plaza')
    if scope == 'all':
        return True
    sharer = User.query.filter_by(id=share.sharer_id).first()
    if not sharer:
        return False
    return can_access_user(viewer, sharer, 'plaza')
