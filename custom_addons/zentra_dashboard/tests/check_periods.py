from datetime import date, datetime
from pathlib import Path
from runpy import run_path
from zoneinfo import ZoneInfo


if __name__ == '__main__':
    source = Path(__file__).resolve().parents[1] / 'models' / 'periods.py'
    assert source.is_file(), 'Dashboard period handling has not been implemented'
    periods = run_path(str(source))
    parse = periods['parse_period']
    buckets = periods['buckets']
    utc_boundary = periods['utc_boundary']
    assert parse(['2024-02-29', '2024-02-29']) == (date(2024, 2, 29), date(2024, 3, 1))
    for invalid in (['2024-01-01', '2025-01-02'], ['2024-02-29', '2024-01-01'], ['20240229', '2024-03-01'], '2024-02-29', [True, 42], ['9999-12-31', '9999-12-31']):
        try:
            parse(invalid)
        except ValueError:
            continue
        raise AssertionError(f'Accepted invalid period: {invalid}')
    assert list(buckets(date(2024, 2, 28), date(2024, 3, 5), 'week', 0)) == [
        (date(2024, 2, 26), date(2024, 2, 28), date(2024, 3, 4)),
        (date(2024, 3, 4), date(2024, 3, 4), date(2024, 3, 5)),
    ]
    ny = ZoneInfo('America/New_York')
    assert utc_boundary(date(2024, 3, 10), ny) == datetime(2024, 3, 10, 5)
    assert utc_boundary(date(2024, 3, 11), ny) == datetime(2024, 3, 11, 4)
    print('Period validation, partial buckets and DST checks passed.')
