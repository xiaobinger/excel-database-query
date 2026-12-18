"""API 响应条件判断工具

用于判断依赖 API 任务的响应是否满足继续执行条件，语法与工作流条件节点保持一致：
- 字段路径：`code`、`data.status`、`data.list.0.id`，也可写 `{{data.status}}`
- 比较符：`>= <= == != > < contains`
- 逻辑组合：`and` / `&&`、`or` / `||`
- 字面量：数字、单/双引号字符串、`true` / `false` / `null`
- 无比较符时按真值判断（如 `data.success`）
"""
import json
import re

_TEMPLATE_RE = re.compile(r'\{\{\s*([^{}]+?)\s*\}\}')
_NUMBER_RE = re.compile(r'^-?\d+(\.\d+)?$')
_PATH_RE = re.compile(r'^[A-Za-z_][\w.\-\[\]]*$')
_OP_RE = re.compile(r'^(.*?)\s*(>=|<=|==|!=|>|<|contains)\s*(.*?)$', re.IGNORECASE)
_KEYWORDS = {'true', 'false', 'null', 'none'}
_MISSING = object()


def _to_text(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def resolve_path(context, path):
    """按点路径/下标路径从上下文取值，未找到返回 _MISSING"""
    path = (path or '').strip()
    if path.startswith('ctx.'):
        path = path[4:]
    parts = [p for p in re.split(r'\.|\[|\]', path) if p != '']
    if not parts:
        return _MISSING
    current = context
    for part in parts:
        if isinstance(current, dict):
            if part in current:
                current = current[part]
            else:
                return _MISSING
        elif isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return _MISSING
        else:
            return _MISSING
    return current


def _parse_literal(text):
    text = (text or '').strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        raw = text[1:-1]
        return raw.replace("\\'", "'").replace('\\"', '"').replace('\\\\', '\\')
    lowered = text.lower()
    if lowered in ('true', 'false'):
        return lowered == 'true'
    if lowered in ('null', 'none'):
        return None
    if _NUMBER_RE.match(text):
        return float(text) if '.' in text else int(text)
    return text


def _operand_value(text, context):
    text = (text or '').strip()
    template_match = _TEMPLATE_RE.fullmatch(text)
    if template_match:
        resolved = resolve_path(context, template_match.group(1))
        return None if resolved is _MISSING else resolved
    lowered = text.lower()
    if context is not None and lowered not in _KEYWORDS and _PATH_RE.match(text):
        resolved = resolve_path(context, text)
        if resolved is not _MISSING:
            return resolved
    return _parse_literal(text)


def _loose_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return _to_text(a).lower() == _to_text(b).lower()
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    return _to_text(a) == _to_text(b)


def _truthy(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return _to_text(value).strip().lower() not in ('', 'false', '0', 'no', 'null', 'none')


def _eval_single(text, context):
    text = (text or '').strip()
    if not text:
        return False
    match = _OP_RE.match(text)
    if not match:
        lowered = text.lower()
        if (context is not None and lowered not in _KEYWORDS
                and not _TEMPLATE_RE.fullmatch(text) and _PATH_RE.match(text)):
            resolved = resolve_path(context, text)
            if resolved is _MISSING:
                return False
            return _truthy(resolved)
        return _truthy(_operand_value(text, context))
    left, op, right = match.group(1).strip(), match.group(2).lower(), match.group(3).strip()
    left_val = _operand_value(left, context)
    right_val = _operand_value(right, context)
    try:
        if op == 'contains':
            return _to_text(right_val).lower() in _to_text(left_val).lower()
        if op in ('>', '<', '>=', '<='):
            left_num = float(left_val)
            right_num = float(right_val)
            return {
                '>': left_num > right_num,
                '<': left_num < right_num,
                '>=': left_num >= right_num,
                '<=': left_num <= right_num,
            }[op]
        if op == '==':
            return _loose_equal(left_val, right_val)
        return not _loose_equal(left_val, right_val)
    except (TypeError, ValueError):
        return False


def evaluate_condition(expression, context):
    """判断表达式是否成立；表达式为空视为不限制（返回 True）"""
    if expression is None:
        return True
    text = str(expression).strip()
    if not text:
        return True
    for or_part in re.split(r'\|\||\s+or\s+', text, flags=re.IGNORECASE):
        conditions = re.split(r'&&|\s+and\s+', or_part, flags=re.IGNORECASE)
        if all(_eval_single(c.strip(), context) for c in conditions if c.strip()):
            return True
    return False


def extract_condition_paths(expression):
    """提取条件表达式中引用到的字段路径（用于拼接跳过原因）"""
    if not expression:
        return []
    paths = []
    for expr in _TEMPLATE_RE.findall(str(expression)):
        path = expr.strip()
        if path.startswith('ctx.'):
            path = path[4:]
        if _PATH_RE.match(path) and path not in paths:
            paths.append(path)
    stripped = _TEMPLATE_RE.sub(' ', str(expression))
    stripped = re.sub(r"'[^']*'|\"[^\"]*\"", ' ', stripped)
    for token in re.findall(r'[A-Za-z_][\w.\-\[\]]*', stripped):
        lowered = token.lower()
        if lowered in _KEYWORDS or lowered in ('and', 'or', 'contains'):
            continue
        if token not in paths:
            paths.append(token)
    return paths


def describe_condition_fields(expression, context, max_value_len=200):
    """生成条件引用字段的当前值摘要，如 data.status=FAILED, code=0"""
    parts = []
    for path in extract_condition_paths(expression):
        value = resolve_path(context, path)
        if value is _MISSING:
            continue
        text = _to_text(value)
        if len(text) > max_value_len:
            text = text[:max_value_len] + '...'
        parts.append(f'{path}={text}')
    return ', '.join(parts)
