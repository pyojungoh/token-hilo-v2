"""IIS ETag → 원본 result.json 파일 기록 시각(epoch 초, 100ns 정밀도).
IIS는 FILETIME 8바이트(리틀엔디언)를 바이트마다 앞자리 0 없이 hex로 이어 붙인다. 예: '15a9f832e283dd1'.
1자리/2자리 바이트가 섞여 경계가 모호하므로 Last-Modified(1초 단위)와 맞는 해석을 고른다."""
from email.utils import parsedate_to_datetime

_FILETIME_EPOCH_OFFSET = 11644473600  # 1601-01-01 → 1970-01-01 (초)


def _splits(s, n):
    """s를 n개 바이트 토큰으로 나누는 모든 경우. 2자리 토큰은 0으로 시작하지 않는다."""
    if n == 0:
        if not s:
            yield []
        return
    if not s or len(s) > 2 * n or len(s) < n:
        return
    for k in (1, 2):
        tok = s[:k]
        if len(tok) < k or (k == 2 and tok[0] == '0'):
            continue
        for rest in _splits(s[k:], n - 1):
            yield [tok] + rest


def _to_epoch(tokens):
    v = 0
    for i, tok in enumerate(tokens):
        v |= int(tok, 16) << (8 * i)
    return v / 1e7 - _FILETIME_EPOCH_OFFSET


def parse_etag_time(etag, last_modified):
    """성공 시 epoch 초(float), 해석 불가면 None."""
    if not etag or not last_modified:
        return None
    try:
        hexpart = etag.split('"')[1].split(':')[0].lower()
        lm = parsedate_to_datetime(last_modified).timestamp()
    except (IndexError, TypeError, ValueError):
        return None
    for tokens in _splits(hexpart, 8):
        t = _to_epoch(tokens)
        if lm <= t < lm + 1:
            return t
    return None
