from contextvars import ContextVar
from decimal import Decimal, InvalidOperation
from functools import wraps
from time import perf_counter

from django.conf import settings

from .models import AIUsage


current = ContextVar("usage", default=None)


def record_tokens(response):
    usage = current.get()
    if usage is None:
        return
    metadata = getattr(response, "usage_metadata", None)
    for field, attr in (("input_tokens", "prompt_token_count"),
                        ("output_tokens", "candidates_token_count"),
                        ("total_tokens", "total_token_count")):
        value = getattr(metadata, attr, None)
        previous = usage.get(field, 0)
        usage[field] = previous + value if previous is not None and isinstance(value, int) else None


def estimate(inputs, outputs):
    if inputs is None or outputs is None:
        return None
    try:
        rates = [Decimal(str(price)) for price in
                 (settings.AI_INPUT_USD_PER_MILLION, settings.AI_OUTPUT_USD_PER_MILLION)]
        if all(rate.is_finite() and 0 <= rate <= 1000000 for rate in rates):
            return (inputs*rates[0] + outputs*rates[1]) / 1000000
    except InvalidOperation:
        return None


def measured(feature):
    def decorate(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            usage = {}
            token = current.set(usage)
            start = perf_counter()
            success = False
            try:
                result = func(*args, **kwargs)
                success = True
                return result
            finally:
                current.reset(token)
                AIUsage.objects.create(
                    feature=feature, model=settings.AI_MODEL, practice=settings.AI_PRACTICE_MODE,
                    duration_ms=(perf_counter()-start)*1000, success=success,
                    estimated_usd=estimate(usage.get("input_tokens"), usage.get("output_tokens")),
                    **usage)
        return wrapper
    return decorate
