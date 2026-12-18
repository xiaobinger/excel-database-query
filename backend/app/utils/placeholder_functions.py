"""系统任务 API 参数占位符函数渲染器

支持在 URL / 请求头 / 请求体 / 表单字段 / 加签密钥中使用占位符函数：
- {{param}}                        普通参数
- {{random(6)}}                    6 位随机数字（首位非 0）
- {{random(6, 'digits')}}          6 位随机数字（允许前导 0）
- {{param | left(6)}}              截取前 6 位
- {{left(param, 6)}}               函数调用写法
- {{param | substr(0, 6)}}         从索引 0 截取 6 位
- {{param | upper}} / lower / trim / md5 / sha256 / base64 / urlencode
- {{timestamp()}} / {{timestamp_ms()}} / {{now('%Y%m%d%H%M%S')}} / {{uuid()}}

不使用 eval，手写解析器，保证表达式安全。
"""
import ast
import base64
import hashlib
import re
import secrets
import string
import time
import uuid
from urllib.parse import quote_plus

from app.utils.helpers import beijing_now


class PlaceholderExpressionError(ValueError):
    """占位符表达式不合法或不支持"""


class _MissingParamError(Exception):
    """表达式引用了未传入的参数（顶层保留原占位符）"""


_MISSING = object()

_PLACEHOLDER_RE = re.compile(r'\{\{\s*(.*?)\s*\}\}', re.DOTALL)
_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<number>-?\d+(?:\.\d+)?)
  | (?P<string>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")
  | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<punct>[(),|])
""", re.VERBOSE)


def _to_text(value):
    if value is _MISSING:
        raise _MissingParamError()
    if value is None:
        return ''
    return str(value)


def _to_int(value, name):
    if value is _MISSING:
        raise _MissingParamError()
    if isinstance(value, bool):
        raise PlaceholderExpressionError(f'{name} 必须为整数')
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise PlaceholderExpressionError(f'{name} 必须为整数，收到: {value}')


def _require_args(args, count, fname, exact=False):
    if len(args) < count or (exact and len(args) > count):
        raise PlaceholderExpressionError(f'{fname} 参数数量不正确')


# ---------- 参数处理函数（第一个参数为当前值，支持管道与函数调用两种写法） ----------

def _func_substr(args):
    _require_args(args, 2, 'substr')
    text = _to_text(args[0])
    start = _to_int(args[1], 'substr 起始位置')
    if start < 0:
        start = max(len(text) + start, 0)
    if len(args) >= 3:
        length = _to_int(args[2], 'substr 截取长度')
        if length < 0:
            raise PlaceholderExpressionError('substr 截取长度不能为负数')
        return text[start:start + length]
    return text[start:]


def _func_left(args):
    _require_args(args, 2, 'left')
    text = _to_text(args[0])
    count = _to_int(args[1], 'left 截取长度')
    if count < 0:
        raise PlaceholderExpressionError('left 截取长度不能为负数')
    return text[:count]


def _func_right(args):
    _require_args(args, 2, 'right')
    text = _to_text(args[0])
    count = _to_int(args[1], 'right 截取长度')
    if count < 0:
        raise PlaceholderExpressionError('right 截取长度不能为负数')
    return '' if count == 0 else text[-count:]


def _func_upper(args):
    _require_args(args, 1, 'upper')
    return _to_text(args[0]).upper()


def _func_lower(args):
    _require_args(args, 1, 'lower')
    return _to_text(args[0]).lower()


def _func_trim(args):
    _require_args(args, 1, 'trim')
    return _to_text(args[0]).strip()


def _func_length(args):
    _require_args(args, 1, 'length')
    return str(len(_to_text(args[0])))


def _func_md5(args):
    _require_args(args, 1, 'md5')
    return hashlib.md5(_to_text(args[0]).encode('utf-8')).hexdigest()


def _func_sha256(args):
    _require_args(args, 1, 'sha256')
    return hashlib.sha256(_to_text(args[0]).encode('utf-8')).hexdigest()


def _func_base64(args):
    _require_args(args, 1, 'base64')
    return base64.b64encode(_to_text(args[0]).encode('utf-8')).decode('ascii')


def _func_urlencode(args):
    _require_args(args, 1, 'urlencode')
    return quote_plus(_to_text(args[0]))


def _func_default(args):
    _require_args(args, 1, 'default')
    value = args[0]
    if value is _MISSING or value is None or value == '' or value == []:
        return args[1] if len(args) > 1 else ''
    return value


def _func_pad_left(args):
    _require_args(args, 2, 'pad_left')
    text = _to_text(args[0])
    width = _to_int(args[1], 'pad_left 宽度')
    fill = _to_text(args[2]) if len(args) > 2 else '0'
    if len(fill) != 1:
        raise PlaceholderExpressionError('pad_left 填充字符必须为单个字符')
    return text.rjust(max(width, 0), fill)


def _func_pad_right(args):
    _require_args(args, 2, 'pad_right')
    text = _to_text(args[0])
    width = _to_int(args[1], 'pad_right 宽度')
    fill = _to_text(args[2]) if len(args) > 2 else ' '
    if len(fill) != 1:
        raise PlaceholderExpressionError('pad_right 填充字符必须为单个字符')
    return text.ljust(max(width, 0), fill)


def _func_replace(args):
    _require_args(args, 3, 'replace')
    return _to_text(args[0]).replace(_to_text(args[1]), _to_text(args[2]))


_VALUE_FUNCS = {
    'substr': _func_substr,
    'left': _func_left,
    'first': _func_left,
    'take': _func_left,
    'right': _func_right,
    'last': _func_right,
    'upper': _func_upper,
    'lower': _func_lower,
    'trim': _func_trim,
    'length': _func_length,
    'md5': _func_md5,
    'sha256': _func_sha256,
    'base64': _func_base64,
    'urlencode': _func_urlencode,
    'default': _func_default,
    'pad_left': _func_pad_left,
    'pad_right': _func_pad_right,
    'replace': _func_replace,
}


# ---------- 生成类函数（不依赖参数值） ----------

def _random_text(args, default_mode='num', forced_mode=None):
    _require_args(args, 1, 'random')
    length = _to_int(args[0], 'random 长度')
    if length < 1 or length > 4096:
        raise PlaceholderExpressionError('random 长度必须在 1-4096 之间')
    if forced_mode:
        mode = forced_mode
    else:
        mode = _to_text(args[1]).strip().lower() if len(args) > 1 else default_mode

    if mode in ('num', 'numeric', 'number'):
        if length == 1:
            return secrets.choice(string.digits[1:])
        return secrets.choice(string.digits[1:]) + ''.join(
            secrets.choice(string.digits) for _ in range(length - 1)
        )
    if mode in ('digits', 'digit'):
        return ''.join(secrets.choice(string.digits) for _ in range(length))

    alphabets = {
        'alnum': string.ascii_letters + string.digits,
        'alphanumeric': string.ascii_letters + string.digits,
        'alpha': string.ascii_letters,
        'alpha_lower': string.ascii_lowercase,
        'lower': string.ascii_lowercase,
        'alpha_upper': string.ascii_uppercase,
        'upper': string.ascii_uppercase,
        'hex': '0123456789abcdef',
        'hex_upper': '0123456789ABCDEF',
    }
    alphabet = alphabets.get(mode)
    if not alphabet:
        raise PlaceholderExpressionError(f'random 不支持的类型: {mode}')
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def _gen_random(args):
    return _random_text(args, default_mode='num')


def _gen_random_digits(args):
    return _random_text(args, forced_mode='digits')


def _gen_random_str(args):
    return _random_text(args, default_mode='alnum')


def _gen_random_int(args):
    _require_args(args, 2, 'random_int', exact=True)
    low = _to_int(args[0], 'random_int 最小值')
    high = _to_int(args[1], 'random_int 最大值')
    if low > high:
        raise PlaceholderExpressionError('random_int 最小值不能大于最大值')
    return secrets.randbelow(high - low + 1) + low


def _gen_uuid(args):
    return str(uuid.uuid4())


def _gen_uuid_hex(args):
    return uuid.uuid4().hex


def _gen_timestamp(args):
    return str(int(time.time()))


def _gen_timestamp_ms(args):
    return str(int(time.time() * 1000))


def _gen_now(args):
    fmt = _to_text(args[0]) if args else '%Y%m%d%H%M%S'
    try:
        return beijing_now().strftime(fmt)
    except ValueError as exc:
        raise PlaceholderExpressionError(f'now 时间格式不正确: {exc}')


_GENERATORS = {
    'random': _gen_random,
    'random_num': _gen_random,
    'random_digits': _gen_random_digits,
    'random_str': _gen_random_str,
    'random_int': _gen_random_int,
    'uuid': _gen_uuid,
    'uuid_hex': _gen_uuid_hex,
    'timestamp': _gen_timestamp,
    'timestamp_ms': _gen_timestamp_ms,
    'now': _gen_now,
}


class _ExpressionParser:
    def __init__(self, expr, params, used_params):
        self.tokens = self._tokenize(expr)
        self.pos = 0
        self.params = params
        self.used_params = used_params

    @staticmethod
    def _tokenize(expr):
        tokens = []
        pos = 0
        while pos < len(expr):
            match = _TOKEN_RE.match(expr, pos)
            if not match:
                raise PlaceholderExpressionError(f'无法解析占位符表达式: {expr}')
            pos = match.end()
            kind = match.lastgroup
            text = match.group()
            if kind == 'ws':
                continue
            if kind == 'number':
                tokens.append(('literal', float(text) if '.' in text else int(text)))
            elif kind == 'string':
                try:
                    tokens.append(('literal', ast.literal_eval(text)))
                except (ValueError, SyntaxError):
                    raise PlaceholderExpressionError(f'占位符字符串字面量不合法: {text}')
            elif kind == 'ident':
                tokens.append(('ident', text))
            else:
                tokens.append((text, text))
        return tokens

    def _peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _advance(self):
        token = self._peek()
        self.pos += 1
        return token

    def parse(self):
        value = self._parse_pipe()
        if self.pos < len(self.tokens):
            raise PlaceholderExpressionError('占位符表达式存在多余内容')
        return value

    def _parse_pipe(self):
        value = self._parse_primary()
        while True:
            token = self._peek()
            if not token or token[0] != '|':
                break
            self.pos += 1
            name_token = self._advance()
            if not name_token or name_token[0] != 'ident':
                raise PlaceholderExpressionError('占位符管道符 "|" 后应为函数名')
            name = name_token[1].lower()
            args = self._parse_optional_args()
            func = _VALUE_FUNCS.get(name)
            if not func:
                raise PlaceholderExpressionError(f'不支持的占位符函数: {name}')
            value = func([value] + args)
        return value

    def _parse_primary(self):
        token = self._advance()
        if not token:
            raise PlaceholderExpressionError('占位符表达式为空')
        kind, text = token
        if kind == 'literal':
            return text
        if kind == 'ident':
            nxt = self._peek()
            if nxt and nxt[0] == '(':
                self.pos += 1
                args = self._parse_args_until_close()
                name = text.lower()
                if name in _GENERATORS:
                    return _GENERATORS[name](args)
                if name in _VALUE_FUNCS:
                    return _VALUE_FUNCS[name](args)
                raise PlaceholderExpressionError(f'不支持的占位符函数: {text}')
            if text in self.params:
                self.used_params.add(text)
                return self.params[text]
            return _MISSING
        raise PlaceholderExpressionError(f'无法解析占位符表达式: {text}')

    def _parse_optional_args(self):
        token = self._peek()
        if token and token[0] == '(':
            self.pos += 1
            return self._parse_args_until_close()
        return []

    def _parse_args_until_close(self):
        args = []
        token = self._peek()
        if token and token[0] == ')':
            self.pos += 1
            return args
        while True:
            args.append(self._parse_pipe())
            token = self._peek()
            if not token:
                raise PlaceholderExpressionError('占位符表达式缺少 ")"')
            if token[0] == ',':
                self.pos += 1
                continue
            if token[0] == ')':
                self.pos += 1
                return args
            raise PlaceholderExpressionError('占位符函数参数格式错误')


def _evaluate(expr, params, used_params):
    parser = _ExpressionParser(expr, params, used_params)
    try:
        return parser.parse()
    except _MissingParamError:
        raise
    except PlaceholderExpressionError:
        raise
    except (TypeError, ValueError) as exc:
        raise PlaceholderExpressionError(f'占位符函数执行失败: {exc}')


def render_placeholder_text(text, params=None, used_params=None):
    """渲染文本中的 {{param}} / {{函数表达式}} 占位符

    - params: 参数字典
    - used_params: 传入 set 时，记录表达式中实际引用到的参数名（用于避免重复附加参数）
    - 未知参数占位符保持原样；函数参数错误抛出 PlaceholderExpressionError
    """
    if text is None:
        return ''
    if not isinstance(text, str):
        text = str(text)
    if not text or '{{' not in text:
        return text

    params = params or {}
    used = used_params if used_params is not None else set()

    def replace(match):
        expr = match.group(1).strip()
        if not expr:
            return match.group(0)
        # 兼容参数名包含点、横线、中文等特殊字符：精确命中参数名时直接替换
        if expr in params:
            used.add(expr)
            value = params[expr]
            return '' if value is None else str(value)

        temp_used = set()
        try:
            result = _evaluate(expr, params, temp_used)
        except _MissingParamError:
            return match.group(0)
        except PlaceholderExpressionError:
            if '(' not in expr and '|' not in expr:
                return match.group(0)
            raise
        if result is _MISSING:
            return match.group(0)
        used.update(temp_used)
        return '' if result is None else str(result)

    return _PLACEHOLDER_RE.sub(replace, text)
