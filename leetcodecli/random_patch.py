"""Add a random unsolved problem option to the LeetCode CLI."""

import inspect
import random as _random

_TOKENS = {'random', 'rand', 'r', '?', '*'}
_CD_NAMES = ('cd', 'cmd_cd', 'do_cd', 'change', 'change_problem')
_TODO_NAMES = ('todo', 'todos', 'todo_problems', 'unsolved', 'unsolved_problems', 'remaining')
_PROBLEM_NAMES = ('problems', 'all_problems', 'problem_list', 'db', 'data')
_CURRENT_NAMES = ('problem', 'current', 'current_problem', 'pid', 'id', 'number')

def _num(value):
    try:
        return int(str(value).strip())
    except Exception:
        return None

def _is_num(value):
    if isinstance(value, bool):
        return False
    return _num(value) is not None

def _status(value):
    if isinstance(value, dict):
        for key in ('status', 'state'):
            if key in value:
                return str(value[key]).lower()
        for key in ('solved', 'done', 'complete', 'completed', 'passed', 'accepted'):
            if value.get(key):
                return 'solved'
        if value.get('failed'):
            return 'failed'
        if value.get('solved') is False or value.get('failed') is False:
            return 'todo'
    for key in ('status', 'state'):
        if hasattr(value, key):
            return str(getattr(value, key)).lower()
    for key in ('solved', 'done', 'complete', 'completed', 'passed', 'accepted'):
        if getattr(value, key, False):
            return 'solved'
    if getattr(value, 'failed', False):
        return 'failed'
    return None

def _unsolved(status):
    return status is None or status not in {'solved', 'done', 'complete', 'completed', 'passed', 'accepted'}

def _number_of(value):
    if _is_num(value):
        return _num(value)
    if isinstance(value, dict):
        for key in ('number', 'num', 'id', 'problem_id', 'pid', 'qid'):
            number = _num(value.get(key))
            if number is not None:
                return number
    for key in ('number', 'num', 'id', 'problem_id', 'pid', 'qid'):
        number = _num(getattr(value, key, None))
        if number is not None:
            return number
    return None

def _numbers(value, bare=False, status_filter=False, depth=0):
    if depth > 5 or value is None or isinstance(value, (str, bytes)):
        return
    if _is_num(value):
        if bare:
            yield _num(value)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if _is_num(key):
                number = _num(key)
                if status_filter:
                    if _unsolved(_status(item)):
                        yield number
                elif bare:
                    yield number
                else:
                    yield from _numbers(item, bare=False, status_filter=True, depth=depth + 1)
                continue
            yield from _numbers(item, bare=bare, status_filter=status_filter, depth=depth + 1)
        number = _number_of(value)
        if number is not None:
            if not status_filter or _unsolved(_status(value)):
                yield number
        return
    if isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            yield from _numbers(item, bare=bare, status_filter=status_filter, depth=depth + 1)
        return
    number = _number_of(value)
    if number is not None:
        if not status_filter or _unsolved(_status(value)):
            yield number

def _pick(self):
    for name in _TODO_NAMES:
        if hasattr(self, name):
            numbers = []
            for candidate in _numbers(getattr(self, name), bare=True, status_filter=False):
                if candidate is not None and candidate not in numbers:
                    numbers.append(candidate)
            if numbers:
                return _random.choice(numbers)
            return None
    for name in _PROBLEM_NAMES:
        if hasattr(self, name):
            numbers = []
            for candidate in _numbers(getattr(self, name), bare=False, status_filter=True):
                if candidate is not None and candidate not in numbers:
                    numbers.append(candidate)
            if numbers:
                return _random.choice(numbers)
    seen = set()
    numbers = []
    for name in dir(self):
        if name.startswith('_'):
            continue
        try:
            value = getattr(self, name)
        except Exception:
            continue
        for candidate in _numbers(value, bare=False, status_filter=True):
            if candidate is not None and candidate not in seen:
                seen.add(candidate)
                numbers.append(candidate)
        if numbers:
            break
    return _random.choice(numbers) if numbers else None

def _set_problem(self, number):
    problem = number
    for name in _PROBLEM_NAMES:
        if hasattr(self, name):
            value = getattr(self, name)
            if isinstance(value, dict):
                problem = value.get(number, value.get(str(number), number))
            elif isinstance(value, (list, tuple, set, frozenset)):
                for item in value:
                    if _number_of(item) == number:
                        problem = item
                        break
            break
    for name in _CURRENT_NAMES:
        if hasattr(self, name):
            current = getattr(self, name)
            if current is None or isinstance(current, (int, str)):
                setattr(self, name, number)
            elif isinstance(current, dict):
                setattr(self, name, problem)
            elif hasattr(current, 'number'):
                setattr(self, name, problem if not isinstance(problem, int) else number)
            else:
                setattr(self, name, number)

def _go(self, number):
    for name in _CD_NAMES:
        method = getattr(self, name, None)
        if not callable(method):
            continue
        try:
            params = list(inspect.signature(method).parameters.values())
        except Exception:
            params = []
        if params and params[0].kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.VAR_POSITIONAL):
            try:
                return method(str(number))
            except TypeError:
                pass
        try:
            _set_problem(self, number)
            return method()
        except TypeError:
            continue
    _set_problem(self, number)

def _random_command(self, arg=None, *args, **kwargs):
    number = _pick(self)
    if number is None:
        print('No unsolved problems.')
        return
    _go(self, number)

def _make_command(name):
    def command(self, arg=None, *args, **kwargs):
        _random_command(self, arg, *args, **kwargs)
    command.__name__ = name
    return command

def _wrap_cd(original):
    def wrapper(self, arg=None, *args, **kwargs):
        text = '' if arg is None else str(arg).strip()
        if text and text.lower() in _TOKENS and not text.isdigit():
            number = _pick(self)
            if number is not None:
                return original(self, str(number), *args, **kwargs)
            print('No unsolved problems.')
            return
        return original(self, arg, *args, **kwargs)
    wrapper.__name__ = getattr(original, '__name__', 'cd')
    wrapper.__wrapped__ = original
    return wrapper

def _patch(klass):
    for name in _CD_NAMES:
        original = getattr(klass, name, None)
        if callable(original) and not getattr(original, '__wrapped__', None):
            setattr(klass, name, _wrap_cd(original))
            break
    if any(hasattr(klass, name) for name in ('main', 'run', 'loop', 'prompt', 'command')):
        for name in ('random', 'rand', 'cmd_random', 'cmd_rand', 'do_random', 'do_rand'):
            if not hasattr(klass, name):
                setattr(klass, name, _make_command(name))

def install():
    try:
        import leetcodecli.cli as cli
    except Exception:
        return
    for value in vars(cli).values():
        if inspect.isclass(value):
            try:
                _patch(value)
            except Exception:
                pass

install()
