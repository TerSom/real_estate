from datetime import UTC, date, datetime, time, timedelta


DAY = timedelta(days=1)


def parse_period(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError('Expected two dates')
    if any(not isinstance(item, str) or len(item) != 10 for item in value):
        raise ValueError('Expected ISO calendar dates')
    start, end = map(date.fromisoformat, value)
    if not (date.min < start <= end < date.max) or (end - start).days >= 366:
        raise ValueError('Expected an ordered period of at most 366 days')
    return start, end + DAY


def utc_boundary(day, tz):
    return datetime.combine(day, time.min, tz).astimezone(UTC).replace(tzinfo=None)


def buckets(start, stop, granularity, week_start):
    cursor = start
    while cursor < stop:
        if granularity == 'week':
            key = cursor - timedelta(days=(cursor.weekday() - week_start) % 7)
            end = key + timedelta(days=7)
        elif granularity == 'month':
            key = cursor.replace(day=1)
            end = date(key.year + (key.month == 12), key.month % 12 + 1, 1)
        else:
            key, end = cursor, cursor + DAY
        yield key, cursor, min(end, stop)
        cursor = end
