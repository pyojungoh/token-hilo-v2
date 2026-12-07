"""채택된 AI 규칙 목록 (파일 보관). 분석기는 active() 만 읽는다.
규칙 항목: rules.normalize 결과 + id + adopted_gid(이 회차 이후에만 투표) + adopted_at + test(검증 성적) + live(채택 후 성적)."""
import json
import os
import threading

from config import RESEARCH_MAX_ACTIVE, RESEARCH_RULES_FILE


class Registry:
    def __init__(self, path=RESEARCH_RULES_FILE):
        self._path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self):
        try:
            with open(self._path, encoding='utf-8') as f:
                data = json.load(f)
            return {'active': data.get('active', []), 'retired': data.get('retired', [])}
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
        """활성 규칙이 가득 차면 검증 성적이 가장 낮은 규칙을 밀어낸다."""
        with self._lock:
            act = self._data['active']
            act.append(rule)
            if len(act) > RESEARCH_MAX_ACTIVE:
                worst = min(act, key=lambda r: r['test']['rate'])
                act.remove(worst)
                self._data['retired'].append(dict(worst, retired_why='더 좋은 규칙에 밀려남'))
            self._save()

    def update_live(self, live_by_id, retire):
        """live_by_id: {규칙 id: 성적}, retire: {규칙 id: 이유}."""
        with self._lock:
            keep = []
            for r in self._data['active']:
                r['live'] = live_by_id.get(r['id'], r.get('live'))
                if r['id'] in retire:
                    self._data['retired'].append(dict(r, retired_why=retire[r['id']]))
                else:
                    keep.append(r)
            self._data['active'] = keep
            self._save()


registry = Registry()
