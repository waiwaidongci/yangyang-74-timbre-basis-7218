import math

from src.domain.spec import FIELDS, REQUIRED_GROUPS, SETTINGS
from src.services.errors import BusinessError


def checked_values(key, values):
    if unknown := values.keys() - FIELDS.keys():
        raise BusinessError(f'{key} 包含未声明字段 {", ".join(sorted(unknown))}')
    cleaned = {}
    for field, declared in FIELDS.items():
        kind = declared.lstrip('?')
        value = values.get(field)
        if value is None and declared.startswith('?'):
            continue
        if kind == 'text':
            if not isinstance(value, str) or not value.strip() or len(value) > 200:
                raise BusinessError(f'{key} 的 {field} 需要 1–200 字符的文本')
            cleaned[field] = value.strip()
            continue
        if type(value) not in (int, float) or abs(value) > 1e12 or not math.isfinite(value):
            raise BusinessError(f'{key} 的 {field} 需要有限数值')
        if kind in ('nonnegative', 'count') and value < 0:
            raise BusinessError(f'{key} 的 {field} 必须非负')
        if kind in ('integer', 'count') and int(value) != value:
            raise BusinessError(f'{key} 的 {field} 必须为整数')
        if kind in ('integer', 'count'):
            cleaned[field] = int(value)
        else:
            cleaned[field] = 0.0 if value == 0 else float(value)
    return cleaned


def checked_rows(rows):
    seen = set()
    cleaned = []
    for row in rows:
        if row.key in seen:
            raise BusinessError(f'记录键重复 {row.key}')
        if row.group not in REQUIRED_GROUPS:
            raise BusinessError(f'{row.key} 的分组未定义')
        seen.add(row.key)
        cleaned.append({'key': row.key, 'group': row.group, 'values': checked_values(row.key, row.values)})
    return sorted(cleaned, key=lambda row: row['key'])


def checked_settings(values):
    if extra := values.keys() - SETTINGS.keys():
        raise BusinessError(f'未知参数 {", ".join(sorted(extra))}')
    output = {}
    for field, (default, minimum, maximum) in SETTINGS.items():
        value = values.get(field, default)
        if type(value) not in (int, float) or not minimum <= value <= maximum:
            raise BusinessError(f'{field} 需要介于 {minimum} 与 {maximum} 的数值')
        if type(default) is int and int(value) != value:
            raise BusinessError(f'{field} 必须是整数')
        output[field] = int(value) if type(default) is int else float(value)
    return output
