from datetime import datetime
from app import db
from app.utils.helpers import beijing_isoformat


class Company(db.Model):
    """公司（组织架构顶层）。"""
    __tablename__ = 'companies'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False, unique=True, comment='公司名称')
    description = db.Column(db.String(300), comment='公司描述')
    sort_order = db.Column(db.Integer, default=0, comment='排序值，越小越靠前')
    is_active = db.Column(db.Boolean, default=True, comment='是否启用')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    departments = db.relationship('Department', backref='company', lazy='dynamic',
                                  cascade='all, delete-orphan')

    def to_dict(self, include_departments=False):
        data = {
            'id': self.id,
            'name': self.name,
            'description': self.description or '',
            'sort_order': self.sort_order or 0,
            'is_active': self.is_active is not False,
            'created_at': beijing_isoformat(self.created_at),
        }
        if include_departments:
            deps = self.departments.order_by(Department.sort_order.asc(), Department.id.asc()).all()
            data['departments'] = [d.to_dict() for d in deps]
        return data

    def __repr__(self):
        return f'<Company {self.name}>'


class Department(db.Model):
    """部门（隶属于公司）。"""
    __tablename__ = 'departments'
    __table_args__ = (
        db.UniqueConstraint('company_id', 'name', name='uq_department_company_name'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False, comment='所属公司ID')
    name = db.Column(db.String(120), nullable=False, comment='部门名称')
    description = db.Column(db.String(300), comment='部门描述')
    sort_order = db.Column(db.Integer, default=0, comment='排序值，越小越靠前')
    is_active = db.Column(db.Boolean, default=True, comment='是否启用')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self, include_company=False):
        data = {
            'id': self.id,
            'company_id': self.company_id,
            'name': self.name,
            'description': self.description or '',
            'sort_order': self.sort_order or 0,
            'is_active': self.is_active is not False,
            'created_at': beijing_isoformat(self.created_at),
        }
        if include_company:
            data['company_name'] = self.company.name if self.company else ''
        return data

    def __repr__(self):
        return f'<Department {self.name}>'
