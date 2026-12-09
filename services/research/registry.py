"""채택된 AI 규칙 목록 (파일 보관). 분석기는 status=='active' 만 투표한다.
규칙 항목: rules.normalize 결과 + id + adopted_gid + status(shadow|active) + promoted_gid + test + live + shadow."""
import json
import os
import threading

from config import RESEARCH_MAX_ACTIVE, RESEARCH_RULES_FILE


def _migrate_rule(r):
    """옛 active 항목에 status 가 없으면 그림자로 내려 60판을 다시 증명하게 한다."""
    out = dict(r)
    if not out.get('status'):
        out['status'] = 'shadow'
        if out.get('promoted_gid') is None:
            out['promoted_gid'] = out.get('adopted_gid')
    return out


class Registry:
    def __init__(self, path=RESEARCH_RULES_FILE):
        self._path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self):
        try:
            with open(self._path, encoding='utf-8') as f:
                data = json.load(f)
            return {
                'active': [_migrate_rule(r) for r in data.get('active', [])],
                'retired': data.get('retired', []),
            }
        except (OSError, ValueError):
            return {'active': [], 'retired': []}

    def _save(self):
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        tmp = self._path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self._data, f, ensure_ascii=False)
        os.replace(tmp, self._path)

    def active(self):
        with self._lock:
            return [dict(r) for r in self._data['active']]

    def retired(self, limit=10):
        with self._lock:
            return [dict(r) for r in self._data['retired'][-limit:]][::-1]

    def has(self, rule):
        with self._lock:
            return any(r['when'] == rule['when'] and r['predict'] == rule['predict']
                       for r in self._data['active'] + self._data['retired'])

    def adopt(self, rule):
        """채택은 그림자로 시작한다. 활성(그림자 포함)이 가득 차면 검증 성적이 가장 낮은 규칙을 밀어낸다."""
        with self._lock:
            item = dict(rule)
            item.setdefault('status', 'shadow')
            item.setdefault('live', {'n': 0, 'hits': 0, 'rate': None})
            act = self._data['active']
            act.append(item)
            if len(act) > RESEARCH_MAX_ACTIVE:
                worst = min(act, key=lambda r: (r.get('test') or {}).get('rate') or 0)
                act.remove(worst)
                self._data['retired'].append(dict(worst, retired_why='더 좋은 규칙에 밀려남'))
            self._save()

    def update_live(self, live_by_id, retire, promote=None):
        """live_by_id: {규칙 id: 성적}, retire: {규칙 id: 이유}, promote: {id: {live, promoted_gid}}."""
        promote = promote or {}
        with self._lock:
            keep = []
            for r in self._data['active']:
                rid = r['id']
                if rid in retire:
                    r['live'] = live_by_id.get(rid, r.get('live'))
                    self._data['retired'].append(dict(r, retired_why=retire[rid]))
                    continue
                if rid in promote:
                    info = promote[rid]
                    r['shadow'] = info.get('live') or live_by_id.get(rid) or r.get('live')
                    r['status'] = 'active'
                    r['promoted_gid'] = info['promoted_gid']
                    r['live'] = {'n': 0, 'hits': 0, 'rate': None}
                else:
                    r['live'] = live_by_id.get(rid, r.get('live'))
                keep.append(r)
            self._data['active'] = keep
            self._save()


registry = Registry()
