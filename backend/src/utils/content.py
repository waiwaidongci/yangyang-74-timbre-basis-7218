import csv
import hashlib
import io
import json


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def safe_cell(value):
    if isinstance(value, (dict, list)):
        return canonical_json(value)
    if isinstance(value, str) and (value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n'))):
        return "'" + value
    return value


def csv_rows(items):
    buffer = io.StringIO(newline='')
    columns = ['key', 'action', *sorted(set().union(*(item.keys() for item in items)) - {'key', 'action'})]
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    for item in items:
        writer.writerow({key: safe_cell(value) for key, value in item.items()})
    return buffer.getvalue()
