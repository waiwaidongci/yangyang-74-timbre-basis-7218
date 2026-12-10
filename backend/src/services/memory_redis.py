"""极小的进程内 Redis 替身。

仅实现本项目实际使用的命令：ping、字符串 set/get（含 ex）、incr/expire、
列表 lpush/ltrim/blpop 以及管道批量执行。用于没有 Redis 的本地验收与
pytest 环境；生产与 Compose 仍使用真实 Redis。
"""

import threading
import time


class MemoryPipeline:
    def __init__(self, client):
        self._client = client
        self._ops = []

    def _queue(self, name, *args, **kwargs):
        self._ops.append((name, args, kwargs))
        return self

    def incr(self, key):
        return self._queue("incr", key)

    def expire(self, key, seconds, nx=False):
        return self._queue("expire", key, seconds, nx=nx)

    def lpush(self, key, *values):
        return self._queue("lpush", key, *values)

    def ltrim(self, key, start, stop):
        return self._queue("ltrim", key, start, stop)

    def execute(self):
        return [getattr(self._client, name)(*args, **kwargs) for name, args, kwargs in self._ops]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class MemoryRedis:
    def __init__(self):
        self._strings = {}
        self._expiry = {}
        self._lists = {}
        self._condition = threading.Condition()

    def ping(self):
        return True

    def _expired(self, key):
        deadline = self._expiry.get(key)
        if deadline is not None and deadline <= time.monotonic():
            self._strings.pop(key, None)
            self._expiry.pop(key, None)
            self._lists.pop(key, None)
            return True
        return False

    def set(self, key, value, ex=None, nx=False):
        if nx and key in self._strings and not self._expired(key):
            return None
        self._strings[key] = value
        if ex is not None:
            self._expiry[key] = time.monotonic() + float(ex)
        else:
            self._expiry.pop(key, None)
        return True

    def get(self, key):
        if self._expired(key):
            return None
        return self._strings.get(key)

    def incr(self, key):
        if self._expired(key):
            return 1
        value = int(self._strings.get(key, 0)) + 1
        self._strings[key] = str(value)
        return value

    def expire(self, key, seconds, nx=False):
        if nx and key in self._expiry and not self._expired(key):
            return 0
        if key not in self._strings and key not in self._lists:
            return 0
        self._expiry[key] = time.monotonic() + float(seconds)
        return 1

    def lpush(self, key, *values):
        with self._condition:
            items = self._lists.setdefault(key, [])
            for value in values:
                items.insert(0, value)
            self._condition.notify_all()
            return len(items)

    def ltrim(self, key, start, stop):
        items = self._lists.get(key)
        if items is not None:
            if stop == -1:
                del items[start:]
            else:
                del items[stop + 1:]
                del items[:start]
        return True

    def blpop(self, key, timeout=None):
        deadline = None if timeout is None else time.monotonic() + float(timeout)
        with self._condition:
            while True:
                items = self._lists.get(key)
                if items:
                    return key, items.pop(0)
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    return None
                self._condition.wait(timeout=remaining if remaining is not None else 1.0)

    def pipeline(self):
        return MemoryPipeline(self)
