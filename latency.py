"""One timing trace per voice turn, propagated by asyncio.to_thread."""
from contextvars import ContextVar
from time import perf_counter
from functools import wraps

trace = ContextVar("voice_trace", default=None)

def timed(name):
    def decorate(fn):
        @wraps(fn)
        def measure(*args, **kwargs):
            metrics = trace.get()
            if metrics is None:
                return fn(*args, **kwargs)
            start = perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                metrics[name] = round((perf_counter()-start)*1000,2)
        return measure
    return decorate
