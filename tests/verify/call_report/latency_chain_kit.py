"""Цепочка задержки одного вопроса: сколько секунд на каждом шаге и кто реально держал звук. Только stdlib, без сети, без вызовов модели.

Читает ровно две вещи (ничего другого, hermes-echo не обходит):
  1. <LOCALAPPDATA>/hermes-echo/home/profiles/echo-sync/logs/echo_calls/*.jsonl   журналы телефонных звонков (UX-trace, call_trace.py)
  2. U1/03_TESTS/corpus_v1/scenarios_n1/runs/20261105-070800/n1_*.json              сохранённый прогон c14 (проба, синтетический голос)

Использование:
  python latency_chain.py                        таблицы Markdown в stdout
  python latency_chain.py --json OUT.json        плюс все эпизоды (числа и метки, без текстов)
  python latency_chain.py --calls DIR --run DIR  другие папки
  python latency_chain.py --selftest             проверка разбора журнала H7 на выдуманных строках (файлов не читает)

Принципы (чтобы не складывать задним числом и не выдумывать):
  * Нулевая точка T0. Телефон: отсечка уха = ear_final.t - lag_ms (последняя отсечка с непустым текстом не позже первого PCM, не старше 20 с).
    Проба c14: точный конец речи пробы (question_speech_end_ms). Это РАЗНЫЕ нули, их нельзя сравнивать как один и тот же момент:
    от настоящего конца речи до отсечки уха есть 300 мс тишины (local_ear.OFFSET_MS, константа кода, не замер) и путь телефон -> сервер (не замерен).
  * Цепочка эпизода это разбиение интервала T0 -> первый PCM по событиям журнала, которые лежат на пути звука. Сумма шагов равна интервалу точно.
    События, которых звук не ждал (параллельная ветка), в сумму не входят и показаны отдельно как отметки от T0.
  * Шаг называется по событию, которым он заканчивается. Что внутри шага (журнал не пишет), остаётся внутри: это «не разложено», а не догадка.
  * Тексты реплик не читаются в вывод: из строк берутся только числа, названия событий и пустой ли текст.
"""
import argparse
import glob
import json
import math
import os
import statistics
import sys
from pathlib import Path

CALLS_DEFAULT = Path(os.environ.get('LOCALAPPDATA', '')) / 'hermes-echo' / 'home' / 'profiles' / 'echo-sync' / 'logs' / 'echo_calls'
RUN_DEFAULT = Path(r'C:\УСТРОЙСТВО 1\U1\03_TESTS\corpus_v1\scenarios_n1\runs\20261105-070800')

LINK_MAX_MS = 20000          # отсечка уха старше этого до первого PCM к звуку не привязывается
FINAL_MAX_MS = 15000         # финал облака позже этого после отсечки считается финалом другого хода и в цепочку не берётся
TAIL_MS = 50                 # допуск на порядок записей в одном тике
CLASSES = ['база', 'модель', 'поиск', 'повтор', 'запинка', 'прочее']
ANSWER_KINDS = {'question', 'lookup', 'answer', 'ack', 'resume', 'replay', 'cached'}
H7_EVENTS = ('fast_job', 'fast_adopted', 'fast_refused', 'fast_partial')
USAGE_KEYS = ('input_tokens', 'output_tokens', 'total_tokens', 'cached_tokens', 'reasoning_tokens')

# группы «кто держал звук»
G_CLOUD = 'ожидание облака (кусок, финал, ответ, делегирование)'
G_JOBWAIT = 'ожидание старта job (журнал H7)'
G_MODEL = 'job и модель до первого текста'
G_SEARCH = 'поиск'
G_OURS = 'наша работа (ухо, классификатор, база, допуск)'
G_MIX = 'ворота + синтез + кадр (не разложено)'
G_PRESYN = 'до синтеза: job + допуск + ворота (не разложено)'
G_SYN = 'синтез SAPI'
G_FRAME = 'очередь и кадр до первого PCM'
G_DECIDE = 'решение контроллера (что внутри, журнал не пишет)'
WAIT_GROUPS = {G_CLOUD, G_JOBWAIT}
WORK_GROUPS = {G_MODEL, G_SEARCH, G_OURS, G_SYN, G_FRAME}
MIX_GROUPS = {G_MIX, G_PRESYN, G_DECIDE}
ALL_GROUPS = [G_CLOUD, G_JOBWAIT, G_MODEL, G_SEARCH, G_OURS, G_DECIDE, G_MIX, G_PRESYN, G_SYN, G_FRAME]


# ---------------------------------------------------------------- числа

def med(values):
    return statistics.median(values) if values else None


def pct(values, q):
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(q * len(s)) - 1)]


def sec(ms, digits=2):
    return '—' if ms is None else f'{ms / 1000:.{digits}f}'


def cell(values):
    """медиана / p90 (n): p90 только от 5 значений, иначе он совпадает с максимумом и ничего не говорит."""
    if not values:
        return '—'
    p90 = pct(values, 0.9) if len(values) >= 5 else None
    return f'{sec(med(values))} / {sec(p90)} ({len(values)})'


def num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


# ---------------------------------------------------------------- звонки

def read_rows(path):
    rows = []
    with open(path, encoding='utf-8', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and num(row.get('t')) is not None and isinstance(row.get('ev'), str):
                rows.append(row)
    return rows


def parse_call(rows, name):
    """Из строк журнала берутся числа и названия. Поля text, first, heard, asked, id не копируются."""
    call = {'name': name, 'rows': len(rows), 'wall': None, 'source': None, 'ready': None, 'first_mic': None, 'elapsed': None,
            'ears': [], 'chunks': [], 'starts': [], 'finals': [], 'decisions': [], 'cues': [], 'open_events': [],
            'h7': {key: [] for key in H7_EVENTS}, 'ear_state': []}
    for row in rows:
        ev, t = row['ev'], row['t']
        if ev == 'call_open':
            call['wall'], call['source'] = row.get('wall'), row.get('source')
        elif ev == 'ready' and call['ready'] is None:
            call['ready'] = t
        elif ev == 'mic' and call['first_mic'] is None:
            call['first_mic'] = num(row.get('first_ms'))
        elif ev == 'call_close':
            call['elapsed'] = num(row.get('elapsed_ms'))
        elif ev == 'ear_final':
            lag = num(row.get('lag_ms'))
            call['ears'].append({'cut': None if lag is None else t - lag, 'txt': t, 'kind': row.get('kind'), 'reason': row.get('reason'),
                                 'has_text': bool(str(row.get('text') or '').strip()), 'lag': lag, 'decode': num(row.get('decode_ms')),
                                 'speech': num(row.get('speech_ms'))})
        elif ev == 'ear_state':
            call['ear_state'].append({'t': t, 'state': row.get('state')})
        elif ev == 'provider':
            kind = row.get('type')
            if kind == 'input_transcript.added':
                call['chunks'].append(t)
            if call['ready'] is None:
                call['open_events'].append((t, kind))
        elif ev == 'user_start':
            call['starts'].append(t)
        elif ev == 'user_final':
            call['finals'].append(t)
        elif ev == 'decision':
            call['decisions'].append({'t': t, 'kind': row.get('kind'), 'reason': row.get('reason'), 'evidence': row.get('evidence')})
        elif ev in ('cue_end', 'cue_cut') and num(row.get('first_ms')) is not None:
            call['cues'].append({'first': row['first_ms'], 'last': num(row.get('last_ms')), 'frames': num(row.get('frames')),
                                 'status': row.get('status') or ('cut' if ev == 'cue_cut' else None), 'end_t': t, 'ev': ev})
        elif ev in H7_EVENTS:
            record = {'t': t}
            for key in ('job', 'on', 'after_ear_ms', 'ttft_ms', 'chars', 'outcome', 'reason', 'released', 'adopted', 'ms', 'ready_ms', 'rule',
                        'prepared') + USAGE_KEYS:
                if key in row:
                    record[key] = row[key]
            call['h7'][ev].append(record)
    call['cues'].sort(key=lambda c: c['first'])
    return call


# --- задания H7: старт и первый текст в часах звонка ---------------------------------------------------------------------

def job_times(call):
    """{номер job: {'start', 'first_text', 'on', 'adopted', 'released', 'how'}} в часах звонка (мс). Старт берётся двумя путями:
    t - ms из fast_adopted и fast_refused (точно), либо отсечка уха + after_ear_ms из fast_job (только когда отсечка определена однозначно)."""
    jobs = {}
    for record in call['h7']['fast_adopted']:
        job = jobs.setdefault(record.get('job'), {})
        if num(record.get('ms')) is not None:
            job['start'], job['how'] = record['t'] - record['ms'], 'fast_adopted'
        if num(record.get('ready_ms')) is not None:
            job['first_text'] = record['t'] - record['ready_ms']
        job['adopted'] = True
        job['on'] = record.get('on')
    for record in call['h7']['fast_refused']:
        job = jobs.setdefault(record.get('job'), {})
        if 'start' not in job and num(record.get('ms')) is not None:
            job['start'], job['how'] = record['t'] - record['ms'], 'fast_refused'
        job['on'] = record.get('on')
    cuts = sorted(e['cut'] for e in call['ears'] if e['cut'] is not None)
    for record in call['h7']['fast_job']:
        job = jobs.setdefault(record.get('job'), {})
        job['on'] = record.get('on')
        job['released'] = bool(record.get('released'))
        job['adopted'] = job.get('adopted') or bool(record.get('adopted'))
        ttft, after = num(record.get('ttft_ms')), num(record.get('after_ear_ms'))
        job['ttft'] = ttft
        if 'start' not in job and after is not None:
            end = record['t'] - (ttft or 0)
            fits = [c + after for i, c in enumerate(cuts) if c + after <= end + TAIL_MS and c + after < (cuts[i + 1] if i + 1 < len(cuts) else float('inf'))]
            if len(fits) == 1:
                job['start'], job['how'] = fits[0], 'after_ear_ms'
        if 'first_text' not in job and ttft is not None and 'start' in job:
            job['first_text'] = job['start'] + ttft
    return jobs


# --- эпизоды ---------------------------------------------------------------------------------------------------------------

def decision_key(d):
    return (d['kind'], d['reason'], d['evidence'])


def classify_phone(decisions):
    reasons = {(d['kind'], str(d['reason'])) for d in decisions}
    kinds = {d['kind'] for d in decisions}
    if 'resume' in kinds:
        return 'прочее'          # продолжение плана после «Нет ответа»: это не ответ на вопрос
    if ('question', 'local_reference') in reasons:
        return 'база'
    if any(k == 'lookup' and r.startswith('sources_') for k, r in reasons):
        return 'поиск'
    if any(k == 'replay' and 'tempo' in r for k, r in reasons):
        return 'запинка'
    if kinds & {'question', 'lookup', 'answer'}:
        return 'модель'
    if 'ack' in kinds:
        return 'повтор'
    return 'прочее'


def phone_label(key):
    """(подпись шага, группа) по концу шага."""
    if key == 'pcm':
        return 'Последнее событие журнала → первый PCM (ворота или удержание + синтез + кадр)', G_MIX
    if key == 'ear_text':
        return 'Ухо: отсечка → текст', G_OURS
    if key == 'chunk_last':
        return 'Облако: отсечка → последний кусок текста', G_CLOUD
    if key == 'final':
        return 'Облако: отсечка → финал хода', G_CLOUD
    if key == 'job_start':
        return 'До старта job (журнал H7)', G_JOBWAIT
    if key == 'job_text':
        return 'Job: старт → первый текст (журнал H7)', G_MODEL
    kind, reason, evidence = key
    reason = str(reason)
    if kind == 'question' and reason == 'cloud_admitted':
        if evidence == 'text':
            return 'Job на финале: финал → первый текст принят (cloud_admitted, text)', G_MODEL
        if evidence == 'reply':
            return 'Облако: собственный ответ модели принят (cloud_admitted, reply)', G_CLOUD
        if evidence == 'delegation':
            return 'Облако: делегирование принято (cloud_admitted, delegation)', G_CLOUD
        return 'Допуск вопроса по финалу (cloud_admitted)', G_OURS
    if kind == 'question' and reason == 'ear_first':
        return 'Ухо: вопрос открыт до финала (ear_first)', G_OURS
    if kind == 'question' and reason == 'local_reference':
        return 'База: ответ найден (local_reference)', G_OURS
    if kind == 'question' and reason == 'admitted_answer':
        return 'Допуск ответа движком (admitted_answer)', G_OURS
    if kind == 'question':
        return 'Вопрос открыт контроллером (question_word, question_mark и др.)', G_DECIDE
    if kind == 'lookup' and reason.startswith('sources_'):
        return 'Поиск: источники вернулись (lookup, sources_*)', G_SEARCH
    if kind == 'lookup':
        return 'Модель без поиска: делегирование или нет источника (lookup)', G_DECIDE
    if kind == 'answer':
        return 'Job: текст принят движком (fast_text_owns)', G_OURS
    if kind == 'ack':
        return 'Повтор опознан (ack)', G_OURS
    if kind == 'resume':
        return 'План продолжен (resume)', G_OURS
    return f'Решение {kind}', G_OURS


def call_has_fast_text(call):
    """Собрана ли сборка звонка с текстовым каналом job: по строкам решений (answer/fast_text_owns, cloud_admitted/text) или по записям H7."""
    if any(call['h7'][key] for key in H7_EVENTS):
        return True
    return any((d['kind'] == 'answer' and d['reason'] == 'fast_text_owns') or (d['kind'] == 'question' and d['reason'] == 'cloud_admitted' and d['evidence'] == 'text')
               for d in call['decisions'])


def phone_episodes(call, jobs=None):
    episodes = []
    jobs = job_times(call) if jobs is None else jobs
    cues = call['cues']
    ears = [e for e in call['ears'] if e['cut'] is not None and e['has_text']]
    prev_first = -10 ** 9
    for cue in cues:
        first = cue['first']
        ep = {'call': call['name'], 'first_pcm_t': first, 'cue_status': cue['status'], 'cue_ms': None if cue['last'] is None else cue['last'] - first + 20,
              'cue_frames': cue['frames'], 'cue_end_mark_ms': None}
        # привязка к уху
        cand = [e for e in ears if e['cut'] <= first + TAIL_MS and first - e['cut'] <= LINK_MAX_MS and e['cut'] > prev_first - 1]
        ear = max(cand, key=lambda e: e['cut']) if cand else None
        decisions = []
        seen = set()
        lo = (ear['cut'] - 600) if ear else first - LINK_MAX_MS
        lo = max(lo, prev_first)
        for d in call['decisions']:
            if d['kind'] in ANSWER_KINDS and lo <= d['t'] <= first + TAIL_MS and decision_key(d) not in seen:
                seen.add(decision_key(d))
                decisions.append(d)
        ep['class'] = classify_phone(decisions)
        ep['fast_text_build'] = call_has_fast_text(call)
        ep['decisions'] = [f"{d['kind']}/{d['reason']}" + (f"/{d['evidence']}" if d['evidence'] else '') for d in decisions]
        ep['linked'] = ear is not None
        prev_first = first
        if cue['last'] is not None and num(cue.get('end_t')) is not None:
            ep['cue_end_mark_ms'] = cue['end_t'] - cue['last']      # от последнего кадра до записи cue_end
        if ear is None:
            ep['t0'] = None
            episodes.append(ep)
            continue
        t0 = ear['cut']
        ep['t0'] = t0
        ep['pcm_ms'] = first - t0
        marks = {'ear_text': ear['txt'] - t0}
        finals = [f for f in call['finals'] if t0 - TAIL_MS <= f <= min(first + 30000, t0 + FINAL_MAX_MS)]
        final = min(finals) if finals else None
        start_marks = [s for s in call['starts'] if s <= (final if final is not None else first)]
        turn_start = max(start_marks) if start_marks else t0 - 60000
        horizon = final if final is not None and final <= first + TAIL_MS else first
        chunks = [c for c in call['chunks'] if turn_start <= c <= horizon + TAIL_MS]
        chunk_last = max(chunks) if chunks else None
        if chunk_last is not None:
            marks['chunk_last'] = chunk_last - t0
        if final is not None:
            marks['final'] = final - t0
        for d in decisions:
            mark = None
            if d['kind'] == 'question' and d['reason'] == 'admitted_answer':
                mark = 'admitted'
            elif (d['kind'] == 'question' and d['reason'] == 'cloud_admitted' and d['evidence'] == 'text') or (d['kind'] == 'answer' and d['reason'] == 'fast_text_owns'):
                mark = 'text_taken'
            elif d['kind'] == 'question' and d['reason'] in ('ear_first', 'local_reference'):
                mark = 'opened_by_ear'
            if mark and mark not in marks and d['t'] >= t0:
                marks[mark] = d['t'] - t0
        ep['marks'] = marks
        # задание H7, которое отдало текст этому звуку
        job_nodes = []
        pick = None
        for number, job in jobs.items():
            ft = job.get('first_text')
            if ft is not None and t0 - 3000 <= ft <= first + TAIL_MS and (job.get('released') or job.get('adopted')):
                if pick is None or ft > jobs[pick]['first_text']:
                    pick = number
        if pick is not None:
            job = jobs[pick]
            ep['job'] = {'on': job.get('on'), 'start_rel': None if job.get('start') is None else job['start'] - t0, 'text_rel': job['first_text'] - t0,
                         'how': job.get('how'), 'adopted': bool(job.get('adopted'))}
            if job.get('start') is not None and job['start'] >= t0:
                job_nodes.append((job['start'], 'job_start'))
            if job['first_text'] >= t0:
                job_nodes.append((job['first_text'], 'job_text'))
        # вход цепочки: чего ждал звук
        reasons = {str(d['reason']) for d in decisions}
        if 'ear_first' in reasons or 'local_ear' in reasons:
            src = 'ear_text'
        elif 'stable_partial' in reasons and chunk_last is not None:
            src = 'chunk_last'
        elif final is not None and final <= first + TAIL_MS:
            src = 'final'
        elif 'ear_text' in marks:
            src = 'ear_text'
        else:
            src = 'chunk_last' if chunk_last is not None else None
        ep['path'] = src
        times = {'ear_text': ear['txt'], 'chunk_last': chunk_last, 'final': final}
        if src is None or times[src] is None or times[src] > first + TAIL_MS:
            ep['segments'] = None
            episodes.append(ep)
            continue
        src_t = times[src]
        chain = [(src_t, src)]
        for d in decisions:
            if d['t'] >= src_t:
                chain.append((d['t'], decision_key(d)))
        chain += [(t, k) for t, k in job_nodes if t >= src_t - 0]
        segments = partition(t0, first, chain)
        ep['segments'] = [(key, dur) for key, dur in segments]
        ep['parallel'] = {k: v for k, v in marks.items() if k != src}
        ep['earlier_decisions'] = sum(1 for d in decisions if d['t'] < src_t)
        episodes.append(ep)
    for index, ep in enumerate(e for e in episodes if e.get('segments') is not None):
        ep['order_in_call'] = index
    return episodes


def partition(t0, first, nodes):
    """Разбиение T0 -> первый PCM по узлам цепочки. Сумма шагов равна first - t0 точно."""
    segments, prev = [], t0
    for t, key in sorted(nodes, key=lambda item: item[0]):
        t = min(max(t, prev), first)
        segments.append((key, t - prev))
        prev = t
    segments.append(('pcm', first - prev))
    return segments


# ---------------------------------------------------------------- проба c14

C14_LABEL = {
    'final': ('Облако: до финала хода', G_CLOUD),
    'delegation': ('Облако: до делегирования', G_CLOUD),
    'lookup_start': ('Поиск: запуск', G_OURS),
    'lookup_end': ('Поиск: источники вернулись', G_SEARCH),
    'ctx_end': ('Контекст отправлен в облако', G_OURS),
    'route': ('Маршрут выбран (content_route)', G_OURS),
    'synth_start': ('До начала синтеза: job, допуск, ворота (журнал не разделяет)', G_PRESYN),
    'synth_end': ('Синтез SAPI', G_SYN),
    'pcm': ('Синтез → первый PCM (очередь + кадр)', G_FRAME),
}


def c14_episodes(run_dir):
    episodes, excluded, files = [], [], []
    for path in sorted(Path(run_dir).glob('n1_*.json')):
        if path.name in ('summary.json', 'run.json', 'summary_h6.json'):
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        scenario = data.get('scenario') or {}
        files.append({'file': path.name, 'ready_ms': num(data.get('ready_ms')), 'started_ms': num(scenario.get('started_ms')), 'steps': len(scenario.get('steps') or [])})
        for step in scenario.get('steps') or []:
            op = step.get('op')
            if op in ('expect',) or step.get('status') != 'played':
                continue
            t0, first = num(step.get('question_speech_end_ms')), num(step.get('first_pcm_ms'))
            if t0 is None or first is None:
                continue
            tag = f"{path.name[:5]}#{step.get('index')}"
            if first < t0:
                excluded.append({'step': tag, 'why': 'звук раньше конца речи пробы (оборванная подача или чужой звук)', 'lat': first - t0})
                continue
            events = step.get('events') or []
            stage = lambda name: [e['ms'] for e in events if e.get('stage') == name and num(e.get('ms')) is not None and e['ms'] >= t0 - 1500]
            ptype = lambda name, **kw: [e['ms'] for e in events if e.get('provider_type') == name and num(e.get('ms')) is not None and e['ms'] >= t0 - 1500
                                        and all(e.get(k) == v for k, v in kw.items())]
            finals = [m for m in stage('final_received') if m <= first + 30000]
            final = min(finals) if finals else None
            partials = [m for m in stage('partial_received') if final is None or m <= final]
            nodes = {}
            if final is not None:
                nodes['final'] = final
            delegations = ptype('delegation.created')
            if delegations:
                nodes['delegation'] = min(delegations)
            side = {}
            for name, key, bucket in (('lookup_start', 'lookup_start', nodes), ('lookup_end', 'lookup_end', nodes), ('context_send_end', 'ctx_end', side),
                                      ('content_route', 'route', side), ('synthesis_start', 'synth_start', nodes), ('synthesis_end', 'synth_end', nodes)):
                values = [m for m in stage(name) if m <= first + TAIL_MS]
                if values:
                    bucket[key] = min(values)
            routes = [e.get('route') for e in events if e.get('stage') == 'content_route']
            note = str(step.get('note') or '')
            if stage('lookup_start'):
                klass = 'поиск'
            elif 'local_reference' in routes:
                klass = 'база'
            elif 'class 16' in note:
                klass = 'запинка'
            elif routes:
                klass = 'модель'
            elif op == 'repeat_current':
                klass = 'повтор'
            else:
                klass = 'прочее'
            before = sorted(k for k, v in nodes.items() if v < t0)
            chain = [(v, k) for k, v in nodes.items() if t0 <= v <= first + TAIL_MS]
            segments = partition(t0, first, chain)
            active = num((step.get('first_pcm_activity') or {}).get('first_active_pcm_ms'))
            ep = {'step': tag, 'op': op, 'form': step.get('form'), 'class': klass, 'boundary': step.get('asr_boundary'), 'route': routes[0] if routes else None,
                  't0': t0, 'pcm_ms': first - t0, 'active_ms': None if active is None else active - t0,
                  'segments': segments, 'nodes_before_t0': before, 'marks': {},
                  'cue_ms': num((step.get('first_pcm_activity') or {}).get('duration_ms')), 'responses': len(step.get('responses') or [])}
            if final is not None:
                ep['marks']['final'] = final - t0
            if partials:
                ep['marks']['chunk_last'] = max(partials) - t0
            for key in ('route', 'ctx_end'):
                if key in side and side[key] >= t0:
                    ep['marks'][key] = side[key] - t0
            if 'synth_start' in nodes and final is not None and final > first:
                ep['marks']['final_after_pcm'] = final - first
            ep['parallel'] = {k: v for k, v in ep['marks'].items() if k not in dict(segments)}
            episodes.append(ep)
    return episodes, excluded, files


# ---------------------------------------------------------------- сводки

def seg_label(source, key):
    if source == 'c14':
        return C14_LABEL.get(key, (str(key), G_OURS))
    return phone_label(key)


def label_order(source):
    if source == 'c14':
        return ['final', 'delegation', 'lookup_start', 'lookup_end', 'ctx_end', 'route', 'synth_start', 'synth_end', 'pcm']
    return ['ear_text', 'chunk_last', 'final', 'job_start', 'job_text']


def label_rank(source, key):
    order = label_order(source)
    if key in order:
        return (0, order.index(key), '')
    if key == 'pcm':
        return (9, 0, '')
    if isinstance(key, tuple):
        kind, reason, evidence = key
        rank = {'question': 1, 'lookup': 2, 'answer': 3, 'ack': 4}.get(kind, 5)
        if reason == 'admitted_answer':
            rank = 6
        return (rank, 0, f'{reason}{evidence}')
    return (8, 0, str(key))


def class_rows(episodes, source):
    by = {k: [] for k in CLASSES}
    for ep in episodes:
        if ep.get('segments') is not None and ep.get('pcm_ms') is not None:
            by[ep['class']].append(ep)
    return by


def merged(ep, source):
    """{подпись: (группа, сумма мс)}: шаги эпизода с одной подписью (разные причины одного решения) складываются в пределах эпизода."""
    out = {}
    for key, dur in ep['segments']:
        label, group = seg_label(source, key)
        old = out.get(label, (group, 0))
        out[label] = (group, old[1] + dur)
    return out


def table_segments(by, source):
    lines = ['| Класс | Шаг (конец шага = событие журнала) | Группа | Медиана / p90, с (n) |', '|---|---|---|---|']
    for klass in CLASSES:
        eps = by[klass]
        if not eps:
            continue
        values, groups, rank = {}, {}, {}
        for ep in eps:
            for key, dur in ep['segments']:
                label, group = seg_label(source, key)
                rank.setdefault(label, label_rank(source, key))
            for label, (group, dur) in merged(ep, source).items():
                values.setdefault(label, []).append(dur)
                groups[label] = group
        for label in sorted(values, key=lambda lb: rank[lb]):
            lines.append(f'| {klass} | {label} | {groups[label]} | {cell(values[label])} |')
        lines.append(f"| **{klass}** | **итого T0 → первый PCM** | | **{cell([ep['pcm_ms'] for ep in eps])}** |")
    return '\n'.join(lines)


def table_marks(by):
    """Накопленные отметки от T0 (параллельные ветки видны рядом, не складываются)."""
    cols = [('ear_text', 'Текст уха'), ('chunk_last', 'Последний кусок облака'), ('final', 'Финал облака'), ('text_taken', 'Первый текст job принят'),
            ('admitted', 'Допуск ответа'), ('route', 'content_route (проба)')]
    lines = ['| Класс | n | ' + ' | '.join(c for _, c in cols) + ' | Первый PCM | Длина первой подсказки (первый кадр → последний) |', '|---|---|' + '---|' * (len(cols) + 2)]
    for klass in CLASSES:
        eps = by[klass]
        if not eps:
            continue
        row = [cell([ep['marks'][k] for ep in eps if k in ep.get('marks', {})]) for k, _ in cols]
        lines.append(f"| {klass} | {len(eps)} | " + ' | '.join(row) + f" | {cell([ep['pcm_ms'] for ep in eps])} | {cell([ep['cue_ms'] for ep in eps if ep.get('cue_ms') is not None])} |")
    return '\n'.join(lines)


def table_idle(by):
    """Сколько звук ждал финала, когда текст вопроса уже был известен (потолок для задания на тексте до финала; не прогноз)."""
    lines = ['| Класс | n | Финал минус текст уха | Финал минус последний кусок облака | Первый PCM минус финал | Первый PCM минус «текст job принят» |', '|---|---|---|---|---|---|']
    for klass in CLASSES:
        eps = [ep for ep in by[klass] if 'final' in ep.get('marks', {}) and ep['marks']['final'] <= ep['pcm_ms']]
        if not eps:
            continue
        ear = [ep['marks']['final'] - ep['marks']['ear_text'] for ep in eps if 'ear_text' in ep['marks']]
        chunk = [ep['marks']['final'] - ep['marks']['chunk_last'] for ep in eps if 'chunk_last' in ep['marks']]
        after = [ep['pcm_ms'] - ep['marks']['final'] for ep in eps]
        held = [ep['pcm_ms'] - ep['marks']['text_taken'] for ep in eps if 'text_taken' in ep['marks']]
        lines.append(f'| {klass} | {len(eps)} | {cell(ear)} | {cell(chunk)} | {cell(after)} | {cell(held)} |')
    return '\n'.join(lines)


def table_holders(by, source):
    used = [g for g in ALL_GROUPS if any(g == seg_label(source, key)[1] for klass in CLASSES for ep in by[klass] for key, _ in ep['segments'])]
    lines = ['| Класс | n | ' + ' | '.join(used) + ' |', '|---|---|' + '---|' * len(used)]
    for klass in CLASSES:
        eps = by[klass]
        if not eps:
            continue
        total = sum(ep['pcm_ms'] for ep in eps)
        shares = {h: 0 for h in used}
        for ep in eps:
            for key, dur in ep['segments']:
                shares[seg_label(source, key)[1]] += dur
        row = [f'{100 * shares[h] / total:.0f}%' if total and shares[h] else '·' for h in used]
        lines.append(f'| {klass} | {len(eps)} | ' + ' | '.join(row) + ' |')
    return '\n'.join(lines)


def table_waitwork(by, source):
    lines = ['| Класс | n | Ожидание (облако, старт job) | Работа (модель, поиск, наша, синтез, кадр) | Не разложено (решение контроллера, ворота, до синтеза) |', '|---|---|---|---|---|']
    for klass in CLASSES:
        eps = by[klass]
        if not eps:
            continue
        total = sum(ep['pcm_ms'] for ep in eps)
        wait = work = mix = 0
        for ep in eps:
            for key, dur in ep['segments']:
                group = seg_label(source, key)[1]
                if group in WAIT_GROUPS:
                    wait += dur
                elif group in WORK_GROUPS:
                    work += dur
                else:
                    mix += dur
        lines.append(f'| {klass} | {len(eps)} | {100 * wait / total:.0f}% | {100 * work / total:.0f}% | {100 * mix / total:.0f}% |')
    return '\n'.join(lines)


def table_biggest(by, source):
    lines = ['| Класс | n | Самый длинный шаг на пути звука: сколько эпизодов (группа) |', '|---|---|---|']
    for klass in CLASSES:
        eps = by[klass]
        if not eps:
            continue
        counts = {}
        for ep in eps:
            merged_ep = merged(ep, source)
            label = max(merged_ep, key=lambda lb: merged_ep[lb][1])
            group = merged_ep[label][0]
            counts[group] = counts.get(group, 0) + 1
        text = '; '.join(f'{g}: {n}' for g, n in sorted(counts.items(), key=lambda item: -item[1]))
        lines.append(f'| {klass} | {len(eps)} | {text} |')
    return '\n'.join(lines)


def table_paths(by):
    lines = ['| Класс | Вход цепочки (чего ждал звук): число эпизодов |', '|---|---|']
    names = {'final': 'финал облака', 'ear_text': 'текст уха', 'chunk_last': 'устойчивый кусок облака'}
    for klass in CLASSES:
        eps = by[klass]
        if not eps:
            continue
        counts = {}
        for ep in eps:
            name = names.get(ep.get('path'), str(ep.get('path')))
            counts[name] = counts.get(name, 0) + 1
        lines.append(f'| {klass} | ' + '; '.join(f'{k}: {v}' for k, v in sorted(counts.items(), key=lambda item: -item[1])) + ' |')
    return '\n'.join(lines)


def table_calls(calls, phone):
    lines = ['| Звонок | Текстовый канал job | Разложено эпизодов | Из них модель | Финал от отсечки, с (медиана) | Первый PCM от отсечки, с (медиана) |', '|---|---|---|---|---|---|']
    for call in calls:
        eps = [e for e in phone if e['call'] == call['name'] and e.get('segments') is not None]
        model = [e for e in eps if e['class'] == 'модель']
        finals = [e['marks']['final'] for e in eps if 'final' in e.get('marks', {})]
        lines.append(f"| {call['name'][:15]} | {'да' if call_has_fast_text(call) else 'нет'} | {len(eps)} | {len(model)} | {sec(med(finals))} | {sec(med([e['pcm_ms'] for e in eps]))} |")
    return '\n'.join(lines)


def table_build(phone):
    lines = ['| Класс | Сборка | n | Финал от отсечки | Первый PCM от отсечки |', '|---|---|---|---|---|']
    for klass in CLASSES:
        for flag, name in ((False, 'без текстового канала job'), (True, 'с текстовым каналом job (05.11 10:27)')):
            eps = [e for e in phone if e.get('segments') is not None and e['class'] == klass and e.get('fast_text_build') == flag]
            if eps:
                finals = [e['marks']['final'] for e in eps if 'final' in e['marks']]
                lines.append(f"| {klass} | {name} | {len(eps)} | {cell(finals)} | {cell([e['pcm_ms'] for e in eps])} |")
    return '\n'.join(lines)


def table_first(phone):
    eps = [e for e in phone if e.get('segments') is not None and 'order_in_call' in e]
    first = [e['pcm_ms'] for e in eps if e['order_in_call'] == 0]
    rest = [e['pcm_ms'] for e in eps if e['order_in_call'] > 0]
    first_m = [e['pcm_ms'] for e in eps if e['order_in_call'] == 0 and e['class'] == 'модель']
    rest_m = [e['pcm_ms'] for e in eps if e['order_in_call'] > 0 and e['class'] == 'модель']
    return (f'Первый разложенный ответ звонка: {cell(first)}; остальные: {cell(rest)}. Только класс «модель»: первый {cell(first_m)}, остальные {cell(rest_m)}.')


def table_h7(calls):
    allj = {k: [] for k in H7_EVENTS}
    for call in calls:
        for key in H7_EVENTS:
            allj[key] += call['h7'][key]
    total = sum(len(v) for v in allj.values())
    out = [f"Записей H7 в журналах: fast_job {len(allj['fast_job'])}, fast_adopted {len(allj['fast_adopted'])}, fast_refused {len(allj['fast_refused'])}, fast_partial {len(allj['fast_partial'])}."]
    if not total:
        out.append('Журнала H7 в этих звонках нет (он появится после выкладки). Разбор его полей готов и проверен `--selftest`; таблицы ниже пусты.')
        return '\n'.join(out)
    lines = ['', '| on | заданий | ttft_ms: медиана / p90 | after_ear_ms: медиана / p90 | принято релизом | отказов | входных токенов, медиана | из них кэш, медиана |', '|---|---|---|---|---|---|---|---|']
    for on in ('ear', 'partial', 'final'):
        rows = [r for r in allj['fast_job'] if r.get('on') == on]
        if not rows:
            continue
        ttft = [r['ttft_ms'] for r in rows if num(r.get('ttft_ms')) is not None]
        after = [r['after_ear_ms'] for r in rows if num(r.get('after_ear_ms')) is not None]
        adopted = sum(1 for r in rows if r.get('adopted'))
        refused = sum(1 for r in allj['fast_refused'] if r.get('on') == on)
        tokens = [r['input_tokens'] for r in rows if num(r.get('input_tokens')) is not None]
        cached = [r['cached_tokens'] for r in rows if num(r.get('cached_tokens')) is not None]
        lines.append(f"| {on} | {len(rows)} | {cell(ttft)} | {cell(after)} | {adopted} | {refused} | {med(tokens) if tokens else '—'} | {med(cached) if cached else '—'} |")
    rules = {}
    for r in allj['fast_refused']:
        rules[r.get('rule')] = rules.get(r.get('rule'), 0) + 1
    gain = [r['ready_ms'] for r in allj['fast_adopted'] if num(r.get('ready_ms')) is not None]
    out += lines
    out.append('')
    out.append('Отказы по правилу: ' + (', '.join(f'{k}: {v}' for k, v in sorted(rules.items(), key=lambda item: -item[1])) or 'нет') + '.')
    out.append(f'Выигрыш принятого задела (сколько его текст уже ждал, `ready_ms`): {cell(gain)}.')
    outcomes = {}
    for r in allj['fast_job']:
        outcomes[r.get('outcome')] = outcomes.get(r.get('outcome'), 0) + 1
    out.append('Исходы заданий: ' + ', '.join(f'{k}: {v}' for k, v in sorted(outcomes.items(), key=lambda item: -item[1])) + '.')
    prepared = [r for r in allj['fast_partial'] if r.get('prepared')]
    out.append(f"fast_partial: всего {len(allj['fast_partial'])}, из них с подготовленным заданием {len(prepared)}.")
    return '\n'.join(out)


def table_open(calls, c14_files):
    """Цепочка открытия: что видит журнал (call_open -> ready -> микрофон -> первая речь -> первый звук). Всё до call_open журнал не пишет."""
    head = ['| Звонок | call_open → ready | ready → первый пакет микрофона | ready → начало первой речи (user_start) | ready → первый текст уха | call_open → первый звук (первый PCM) | Конец звонка |',
            '|---|---|---|---|---|---|---|']
    lines = list(head)
    cols = {k: [] for k in ('ready', 'mic', 'speech', 'ear', 'sound')}
    for call in calls:
        ready = call['ready']
        mic = None if ready is None or call['first_mic'] is None else call['first_mic'] - ready
        speech = None if ready is None or not call['starts'] else min(call['starts']) - ready
        ear = None if ready is None or not call['ears'] else min(e['txt'] for e in call['ears']) - ready
        sound = call['cues'][0]['first'] if call['cues'] else None
        for key, value in (('ready', ready), ('mic', mic), ('speech', speech), ('ear', ear), ('sound', sound)):
            if value is not None:
                cols[key].append(value)
        lines.append(f"| {call['name'][:15]} | {sec(ready)} | {sec(mic)} | {sec(speech)} | {sec(ear)} | {sec(sound)} | {sec(call['elapsed'], 0) if call['elapsed'] else '—'} |")
    lines.append('| **медиана / p90 (n)** | ' + ' | '.join(f'**{cell(cols[k])}**' for k in ('ready', 'mic', 'speech', 'ear', 'sound')) + ' | |')
    c14 = ['', '| Прогон c14, файл | ready_ms (проба: соединение и рукопожатие), с | начало первого шага, с |', '|---|---|---|']
    for item in c14_files:
        c14.append(f"| {item['file'][:5]} | {sec(item['ready_ms'])} | {sec(item['started_ms'])} |")
    return '\n'.join(lines + c14)


# ---------------------------------------------------------------- самопроверка H7

def selftest():
    """Выдуманные строки журнала в том виде, как их пишет fast_text.py (поля из h7-report.md и из кода), через тот же разбор."""
    rows = [
        {'t': 0, 'ev': 'call_open', 'wall': 'x', 'source': 'phone'},
        {'t': 3000, 'ev': 'ready'},
        {'t': 10000, 'ev': 'user_start'},
        {'t': 10500, 'ev': 'provider', 'type': 'input_transcript.added'},
        {'t': 12000, 'ev': 'provider', 'type': 'input_transcript.added'},
        {'t': 12100, 'ev': 'ear_final', 'text': 'x', 'kind': 'question', 'reason': 'question_word', 'lag_ms': 120, 'decode_ms': 50, 'speech_ms': 2000},
        {'t': 12200, 'ev': 'fast_partial', 'id': 'x', 'text': 'x', 'prepared': 1},
        {'t': 12500, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'},
        {'t': 13900, 'ev': 'fast_adopted', 'job': 1, 'on': 'ear', 'ms': 1800, 'ready_ms': 500},
        {'t': 13950, 'ev': 'decision', 'kind': 'question', 'reason': 'admitted_answer'},
        {'t': 14000, 'ev': 'cue_end', 'status': 'completed', 'first_ms': 14000, 'last_ms': 17000, 'frames': 150},
        {'t': 14100, 'ev': 'user_final', 'text': 'x'},
        {'t': 14200, 'ev': 'fast_job', 'job': 1, 'on': 'ear', 'after_ear_ms': 150, 'ttft_ms': 1300, 'chars': 80, 'outcome': 'ok', 'reason': '-',
         'released': 1, 'adopted': 1, 'first': 'x', 'input_tokens': 900, 'cached_tokens': 600, 'output_tokens': 40, 'total_tokens': 940, 'reasoning_tokens': 0},
        {'t': 14300, 'ev': 'fast_refused', 'job': 2, 'rule': 'numbers', 'on': 'final', 'heard': 'x', 'asked': 'x', 'ms': 700},
    ]
    call = parse_call(rows, 'selftest')
    jobs = job_times(call)
    assert jobs[1]['start'] == 12100 and jobs[1]['first_text'] == 13400, jobs
    eps = phone_episodes(call, jobs)
    assert len(eps) == 1, eps
    ep = eps[0]
    cut = 12100 - 120
    assert ep['t0'] == cut and ep['pcm_ms'] == 14000 - cut, ep
    assert abs(sum(d for _, d in ep['segments']) - ep['pcm_ms']) < 1e-9, ep['segments']
    assert ep['class'] == 'модель' and ep['path'] == 'ear_text', ep
    assert [k for k, _ in ep['segments']][0] == 'ear_text', ep['segments']
    assert 'job_text' in [k for k, _ in ep['segments']], ep['segments']
    assert ep['job']['start_rel'] == 12100 - cut, ep['job']
    text = table_h7([call])
    assert 'fast_job 1' in text and 'numbers: 1' in text and 'ear' in text, text
    # job на финале без разбора: старт по after_ear_ms единственной отсечки
    rows2 = [{'t': 5000, 'ev': 'ear_final', 'text': 'x', 'kind': 'question', 'reason': 'q', 'lag_ms': 100},
             {'t': 9000, 'ev': 'fast_job', 'job': 7, 'on': 'final', 'after_ear_ms': 2500, 'ttft_ms': 1200, 'outcome': 'ok', 'released': 1, 'adopted': 0}]
    jobs2 = job_times(parse_call(rows2, 's2'))
    assert jobs2[7]['start'] == 4900 + 2500 and jobs2[7]['how'] == 'after_ear_ms', jobs2
    print('selftest: ok (разбор fast_job, fast_adopted, fast_refused, fast_partial, цепочка и разбиение сходятся)')


# ---------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--calls', default=str(CALLS_DEFAULT))
    parser.add_argument('--run', default=str(RUN_DEFAULT))
    parser.add_argument('--json', default=None)
    parser.add_argument('--selftest', action='store_true')
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if args.selftest:
        selftest()
        return 0

    paths = sorted(glob.glob(os.path.join(args.calls, '*.jsonl')))          # только эта папка, без обхода вглубь
    calls = [parse_call(read_rows(p), Path(p).stem) for p in paths]
    phone = []
    for call in calls:
        phone += phone_episodes(call)
    linked = [e for e in phone if e.get('segments') is not None]
    c14, excluded, c14_files = c14_episodes(args.run)

    print('## Источники и объём\n')
    print(f'* Журналы звонков: {len(calls)} файлов, {sum(c["rows"] for c in calls)} строк, папка `echo_calls` без обхода вглубь.')
    print(f'* Звуковых подсказок с первым PCM: {len(phone)}; привязано к отсечке уха и разложено по цепочке: {len(linked)}; без привязки: {len(phone) - len(linked)}.')
    print(f'* Проба c14: {len(c14_files)} файла сцен, {len(c14)} шагов с измеримой задержкой, исключено {len(excluded)} (звук раньше конца речи пробы).')
    unlinked = {}
    for e in phone:
        if e.get('segments') is None:
            unlinked[e['class']] = unlinked.get(e['class'], 0) + 1
    print('* Без привязки к уху по классам: ' + (', '.join(f'{k}: {v}' for k, v in sorted(unlinked.items())) or 'нет') + '.')
    print()

    pby = class_rows(phone, 'phone')
    print('## Телефон: цепочка от отсечки уха до первого PCM\n')
    print(table_segments(pby, 'phone'))
    print('\n### Накопленные отметки от T0 (параллельные ветки рядом, не складываются)\n')
    print(table_marks(pby))
    print('\n### Сколько звук ждал финала при уже известном тексте (потолок, не прогноз)\n')
    print(table_idle(pby))
    print('\n### Вход цепочки\n')
    print(table_paths(pby))
    print('\n### Доля времени пути звука по группам (сумма по эпизодам, точное разбиение)\n')
    print(table_holders(pby, 'phone'))
    print('\n### Ожидание, работа, не разложено\n')
    print(table_waitwork(pby, 'phone'))
    print('\n### Самый длинный шаг\n')
    print(table_biggest(pby, 'phone'))
    print('\n### По звонкам\n')
    print(table_calls(calls, phone))
    print('\n' + table_first(phone))
    print('\n### По сборкам\n')
    print(table_build(phone))

    cby = class_rows(c14, 'c14')
    print('\n## Проба c14: цепочка от конца речи пробы до первого PCM\n')
    print(table_segments(cby, 'c14'))
    print('\n### Накопленные отметки от T0\n')
    print(table_marks(cby))
    print('\n### Сколько звук ждал финала при уже известном тексте облака (потолок, не прогноз)\n')
    print(table_idle(cby))
    print('\n### Доля времени пути звука по группам\n')
    print(table_holders(cby, 'c14'))
    print('\n### Ожидание, работа, не разложено\n')
    print(table_waitwork(cby, 'c14'))
    print('\n### Самый длинный шаг\n')
    print(table_biggest(cby, 'c14'))
    if excluded:
        print('\nИсключено из c14: ' + ', '.join(f"{e['step']} ({sec(e['lat'])} с)" for e in excluded) + '.')
    silence = [e['active_ms'] - e['pcm_ms'] for e in c14 if e.get('active_ms') is not None]
    print(f'\nТишина в начале первого PCM (первый активный минус первый PCM): {cell(silence)}.')
    paths_b = {}
    for e in c14:
        paths_b[e['boundary']] = paths_b.get(e['boundary'], 0) + 1
    print('Граница, по которой принят вопрос (asr_boundary), шагов: ' + ', '.join(f'{k}: {v}' for k, v in sorted(paths_b.items(), key=lambda item: -item[1])) + '.')

    print('\n## Журнал H7\n')
    print(table_h7(calls))
    jobs_in_eps = [e for e in linked if e.get('job')]
    print(f'\nЭпизодов с заданием H7 в цепочке: {len(jobs_in_eps)}.')

    print('\n## Открытие звонка\n')
    print(table_open(calls, c14_files))
    states = [s for call in calls for s in call['ear_state']]
    print(f'\nЗаписей ear_state в этих звонках: {len(states)}.')

    cue_ms = [e['cue_ms'] for e in phone if e.get('cue_ms') is not None]
    ends = [e['cue_end_mark_ms'] for e in phone if e.get('cue_end_mark_ms') is not None]
    print(f'\nДлина подсказки (первый кадр → последний кадр), с: {cell(cue_ms)}. От последнего кадра до записи cue_end, с: {cell(ends)}.')

    if args.json:
        slim = lambda eps: [{k: v for k, v in e.items() if k not in ('decisions_raw',)} for e in eps]
        payload = {'phone': slim(phone), 'c14': slim(c14), 'c14_excluded': excluded,
                   'calls': [{'name': c['name'], 'ready': c['ready'], 'first_mic': c['first_mic'], 'elapsed': c['elapsed']} for c in calls]}
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
        print(f'\nЭпизоды записаны: {args.json}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
