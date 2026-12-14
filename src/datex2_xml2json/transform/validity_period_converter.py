"""
Converts DATEX II validity time specifications (overall start/end time, validPeriods and exceptionPeriods)
into CIFS validities, i.e. starttime, endtime and an optional weekly schedule (e.g. {'monday': '05:00-22:00'}).

As a CIFS schedule can only express one weekly pattern between starttime and endtime, a DATEX II validity
whose periods apply different times of day to the same weekday is split into multiple consecutive
validities, each with its own weekly pattern.

All computations use local wall-clock time (offsets are dropped), as start and end of a period may have
different offsets if the period spans a daylight saving time change.
"""

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from datex2_xml2json.util import JsonDict

logger = logging.getLogger(__name__)

WEEKDAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
START_OF_DAY = '00:00'
# Open question: should END_OF_DAY be '00:00', '24:00' or '00:59'
# (see https://www.waze.com/discuss/t/cifs-feed-json-format-for-schedule-field-daily-hours-documentation-only-shows-xml-example/403942/2)
END_OF_DAY = '23:59'
DAY = timedelta(days=1)
# Gaps up to this length are ignored when checking whether a validity is one continuous time range
# (e.g. a period ending at 23:59 and another one starting at 00:00 of the next day)
MAX_IGNORED_GAP = timedelta(minutes=1)
# Local time zone: datetimes with offset (like startOfPeriod) are converted into it, as schedules describe local
# wall-clock times. It is also used to add a UTC offset to a validity start or end which does not coincide with
# the start or end of a DATEX II period (whose original value, including offset, is used otherwise).
LOCAL_TIMEZONE = ZoneInfo('Europe/Berlin')
# Periods are expanded into daily time ranges up to this span after their start (see _capped_end)
MAX_PERIOD_SPAN = timedelta(days=2 * 366)
MAX_CAP_MARGIN = timedelta(days=8)
LATEST_END = datetime(9999, 12, 30)  # noqa: DTZ001 (naive local time, like all internal datetimes)

Interval = tuple[datetime, datetime]
"""Time range from inclusive start to exclusive end, as naive local wall-clock datetimes."""


@dataclass
class _Segment:
    """Consecutive days of a validity which share one weekly pattern of daily time ranges."""

    pattern: dict[str, tuple[str, ...]]
    days: list[date]
    # Weekdays within the segment without any time range. Such a weekday must not be added to the pattern later.
    idle_weekdays: set[str] = field(default_factory=set)
    # Weekday and start of the first day, if its time ranges may be cut versions of later ones (see _segments)
    cut_first_day: tuple[str, str] | None = None
    # A segment is closed after a last day, whose time ranges are cut versions of the pattern (see _segments)
    closed: bool = False


def _local(iso_datetime_string: str) -> datetime:
    """Returns a DATEX II datetime as naive LOCAL_TIMEZONE wall-clock time. A datetime without offset is assumed
    to be local already."""
    value = datetime.fromisoformat(iso_datetime_string)
    return value.astimezone(LOCAL_TIMEZONE).replace(tzinfo=None) if value.tzinfo else value


def _time_of_day(iso_time_string: str) -> timedelta:
    """Returns the time since midnight of a DATEX II time of day like 05:00:00.000+01:00 or 08:00:00.
    Times of day are always interpreted as local wall-clock times: their offset is ignored, as DATEX II
    publications do not handle time zones of recurring times correctly. Seconds are ignored as well."""
    hours, minutes = iso_time_string[:5].split(':')
    return timedelta(hours=int(hours), minutes=int(minutes))


def _applicable_weekdays(valid_period: JsonDict) -> set[str]:
    """Return set of weekdays from recurringDayWeekMonthPeriod/comDayWeekMonth/applicableDay.
    Note: no other models are supported than this, currently. No checks are performed to detect other content."""
    days = {
        day
        for recurring_period in valid_period.get('recurringDayWeekMonthPeriod') or []
        for day in recurring_period.get('comDayWeekMonth', {}).get('applicableDay', [])
    }
    return days or set(WEEKDAYS)


def _is_recurring(period: JsonDict) -> bool:
    return bool(period.get('recurringTimePeriodOfDay') or period.get('recurringDayWeekMonthPeriod'))


def _recurring_intervals(period: JsonDict, period_start: datetime, period_end: datetime) -> list[Interval]:
    """
    Returns the daily time ranges of a recurring period on every applicable day, cut to startOfPeriod and
    endOfPeriod (a time range only partly within the period is retained in part).
    Without recurringTimePeriodOfDay, whole applicable days are included.
    An end time not after the start time denotes a time range ending on the next day.
    """
    applicable_weekdays = _applicable_weekdays(period)
    times_of_day = [
        (_time_of_day(time_of_day['startTimeOfPeriod']), _time_of_day(time_of_day['endTimeOfPeriod']))
        for time_of_day in period.get('recurringTimePeriodOfDay') or []
    ]

    intervals = []
    day = period_start.date()
    while day <= period_end.date():
        if WEEKDAYS[day.weekday()] in applicable_weekdays:
            midnight = datetime.combine(day, time())
            daily_ranges = [(midnight + start, midnight + end + (DAY if end <= start else timedelta())) for start, end in times_of_day]
            for start, end in daily_ranges or [(midnight, midnight + DAY)]:
                interval = (max(start, period_start), min(end, period_end))
                if interval[0] < interval[1]:
                    intervals.append(interval)
        day += DAY
    return intervals


def _capped_end(period_start: datetime, period_end: datetime) -> datetime:
    """
    Caps period_end to MAX_PERIOD_SPAN after period_start, so that (practically) open-ended periods like those
    ending 9999-12-31 neither need to be expanded day by day nor overflow the date range. As the end of the last
    validity is replaced by the overall end time, capping only affects validities, whose periods change after it.
    """
    latest_end = LATEST_END if period_start >= LATEST_END - MAX_PERIOD_SPAN else period_start + MAX_PERIOD_SPAN
    return min(period_end, latest_end)


def _intervals(
    periods: list[JsonDict], overall_start: datetime | None, overall_end: datetime | None, skip_unbounded: bool = False
) -> list[Interval] | None:
    """
    Returns the time ranges described by periods, or None if a period has no start (unless skip_unbounded,
    which skips such periods). A period without end (neither its own nor an overall end) is open-ended: it is
    expanded up to MAX_PERIOD_SPAN (see _capped_end).
    """
    intervals: list[Interval] = []
    for period in periods:
        period_start = _local(period['startOfPeriod']) if period.get('startOfPeriod') else overall_start
        period_end = _local(period['endOfPeriod']) if period.get('endOfPeriod') else overall_end
        if period_start is None:
            if skip_unbounded:
                logger.warning('Period %s has no start, it is ignored', period)
                continue
            logger.warning('Period %s has no start, cannot derive a schedule', period)
            return None
        period_end = _capped_end(period_start, period_end or LATEST_END)
        if _is_recurring(period):
            intervals.extend(_recurring_intervals(period, period_start, period_end))
        elif period_start < period_end:
            intervals.append((period_start, period_end))
    return intervals


def _clip(intervals: list[Interval], overall_start: datetime | None, overall_end: datetime | None) -> list[Interval]:
    """Clips intervals to [overall_start, overall_end] (if given) and drops intervals which end up empty, as
    periods must not extend the overall validity."""
    clipped = []
    for start, end in intervals:
        clipped_start = max(start, overall_start) if overall_start else start
        clipped_end = min(end, overall_end) if overall_end else end
        if clipped_start < clipped_end:
            clipped.append((clipped_start, clipped_end))
    return clipped


def _union(intervals: list[Interval]) -> list[Interval]:
    """Returns sorted, non-overlapping intervals, merging overlapping and adjacent ones."""
    merged: list[Interval] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _subtract(intervals: list[Interval], exceptions: list[Interval]) -> list[Interval]:
    result = []
    for interval in intervals:
        pieces = [interval]
        for exception_start, exception_end in exceptions:
            pieces = [
                piece
                for start, end in pieces
                for piece in ((start, min(end, exception_start)), (max(start, exception_end), end))
                if piece[0] < piece[1]
            ]
        result.extend(pieces)
    return result


def _split_at_midnight(intervals: list[Interval]) -> dict[date, list[Interval]]:
    """Returns the intervals per day, splitting intervals spanning midnight
    (see https://www.waze.com/discuss/t/cifs-feed-json-format-for-schedule-field-daily-hours-documentation-only-shows-xml-example/403942/2)."""
    days: dict[date, list[Interval]] = {}
    for start, end in intervals:
        while start < end:
            piece_end = min(end, datetime.combine(start.date() + DAY, time()))
            days.setdefault(start.date(), []).append((start, piece_end))
            start = piece_end
    return days


def _time_range(interval: Interval) -> str:
    start, end = interval
    end_of_range = END_OF_DAY if end == datetime.combine(start.date() + DAY, time()) else f'{end:%H:%M}'
    return f'{start:%H:%M}-{end_of_range}'


def _cut_start(time_ranges: tuple[str, ...], cut: str) -> tuple[str, ...]:
    """Returns time_ranges (HH:MM-HH:MM) cut to start at cut, e.g. ('08:00-16:00',) cut at 09:00 is ('09:00-16:00',)."""
    return tuple(f'{max(start, cut)}-{end}' for start, end in (time_range.split('-') for time_range in time_ranges) if end > cut)


def _cut_end(time_ranges: tuple[str, ...], cut: str) -> tuple[str, ...]:
    """Returns time_ranges (HH:MM-HH:MM) cut to end at cut, e.g. ('08:00-16:00',) cut at 12:00 is ('08:00-12:00',)."""
    return tuple(f'{start}-{min(end, cut)}' for start, end in (time_range.split('-') for time_range in time_ranges) if start < cut)


def _segments(days: dict[date, list[Interval]], overall_start: datetime | None, overall_end: datetime | None) -> list[_Segment]:
    """
    Groups consecutive days into segments, which can each be described by one weekly pattern. A segment is
    extended by the next day, as long as
    * the day has the same time ranges as previous days of the same weekday within the segment, and
    * no day without time ranges falls on a weekday which has time ranges in the segment.

    As a validity's starttime and endtime cut its schedule, the first and the last day of a segment may have cut
    versions of the time ranges of the same weekday (e.g. 09:00-16:00 instead of 08:00-16:00, if the period starts
    at 09:00): the first day's time ranges are replaced by the full ones of the next day of the same weekday, and a
    last day with time ranges cut at their end closes the segment.
    This requires the validity to start (end) at the start (end) of the first (last) day's time ranges, which is
    not the case for the first (last) segment, if it starts (ends) at a different overall start (end) time.
    """
    segments: list[_Segment] = []
    current: _Segment | None = None
    day, last_day = min(days), max(days)
    while day <= last_day:
        weekday = WEEKDAYS[day.weekday()]
        time_ranges = tuple(_time_range(interval) for interval in days[day]) if day in days else None
        if time_ranges is None:
            if current is not None and weekday in current.pattern:
                current = None
            elif current is not None:
                current.idle_weekdays.add(weekday)
            day += DAY
            continue

        pattern_ranges = current.pattern.get(weekday) if current is not None else None
        may_cut_end = day < last_day or overall_end is None or overall_end == days[day][-1][1]
        if current is None or current.closed:
            extends, closes = False, False
        elif pattern_ranges == time_ranges:
            extends, closes = True, False
        elif current.cut_first_day is not None and current.cut_first_day[0] == weekday:
            # first recurrence of the first day's weekday: the first day may have had cut time ranges
            extends, closes = pattern_ranges == _cut_start(time_ranges, current.cut_first_day[1]), False
        elif pattern_ranges is None:
            extends, closes = weekday not in current.idle_weekdays, False
        else:
            extends = closes = may_cut_end and time_ranges == _cut_end(pattern_ranges, time_ranges[-1].split('-')[1])

        if extends and current is not None:
            if current.cut_first_day is not None and current.cut_first_day[0] == weekday:
                current.cut_first_day = None
            if not closes:
                current.pattern[weekday] = time_ranges
            current.closed = closes
            current.days.append(day)
        else:
            may_cut_start = bool(segments) or overall_start is None or overall_start == days[day][0][0]
            current = _Segment({weekday: time_ranges}, [day])
            current.cut_first_day = (weekday, time_ranges[0].split('-')[0]) if may_cut_start else None
            segments.append(current)
        day += DAY
    return segments


def _is_continuous(intervals: list[Interval]) -> bool:
    return all(next_start - end <= MAX_IGNORED_GAP for (_, end), (next_start, _) in zip(intervals, intervals[1:], strict=False))


def _schedule(segment: _Segment) -> dict[str, str]:
    """Converts the weekly pattern of segment into a CIFS schedule, collapsing all weekdays to a single
    'everyday' value, if all are equal."""
    converted = {day: ','.join(segment.pattern[day]) for day in WEEKDAYS if day in segment.pattern}
    if len(converted) == len(WEEKDAYS) and len(set(converted.values())) == 1:
        return {'everyday': converted['monday']}
    return converted


def _validities(
    valid_periods: list[JsonDict] | None,
    exception_periods: list[JsonDict] | None,
    overall_start: datetime | None,
    overall_end: datetime | None,
) -> list[tuple[Interval, dict[str, str] | None]] | None:
    """
    Returns time range and schedule (None, if the time range is continuous) per segment, or None, if
    no schedule can be derived. Returns an empty list, if the periods are never active (e.g. as exception
    periods cover all valid periods).
    """
    if not valid_periods:
        return None
    intervals = _intervals(valid_periods, overall_start, overall_end)
    exceptions = _intervals(exception_periods or [], overall_start, overall_end, skip_unbounded=True) or []
    if intervals is None:
        return None
    active_intervals = _subtract(_union(_clip(intervals, overall_start, overall_end)), _union(exceptions))
    if not active_intervals:
        return []
    if _is_continuous(active_intervals):
        # A single continuous time range needs neither a schedule nor a split into segments
        return [((active_intervals[0][0], active_intervals[-1][1]), None)]
    days = _split_at_midnight(active_intervals)

    validities: list[tuple[Interval, dict[str, str] | None]] = []
    for segment in _segments(days, overall_start, overall_end):
        segment_intervals = _union([interval for day in segment.days for interval in days[day]])
        time_range = (segment_intervals[0][0], segment_intervals[-1][1])
        validities.append((time_range, None if _is_continuous(segment_intervals) else _schedule(segment)))
    return validities


def schedule(valid_periods: list[JsonDict] | None, exception_periods: list[JsonDict] | None) -> dict[str, str] | None:
    """
    Converts DATEX II validPeriods and exceptionPeriods into a single CIFS schedule (e.g. {'monday': '05:00-22:00', ...}).
    Returns None if there is no valid period, they describe one continuous time range, as overall start and
    end time already describe it, or they are never active.
    Raises ValueError if the periods cannot be described by a single schedule; use convert_periods instead.
    """
    validities = _validities(valid_periods, exception_periods, None, None)
    if not validities:
        return None
    if len(validities) > 1:
        raise ValueError('Periods need to be split into multiple schedules')
    return validities[0][1]


def _iso_string(local_datetime: datetime, original_strings: dict[datetime, str]) -> str:
    """Returns the original DATEX II string of local_datetime, if available, to retain its offset and format."""
    if local_datetime in original_strings:
        return original_strings[local_datetime]
    return local_datetime.replace(tzinfo=LOCAL_TIMEZONE).isoformat()


def convert_periods(
    starttime: str | None,
    endtime: str | None,
    valid_periods: list[JsonDict] | None,
    exception_periods: list[JsonDict] | None,
) -> list[JsonDict]:
    """
    Converts overall start and end time, validPeriods and exceptionPeriods into a list of CIFS validities
    ({'starttime': ..., 'endtime': ..., 'schedule': ...}). Multiple validities are returned, if the periods
    cannot be described by a single weekly schedule. The overall start and end time are retained as start of
    the first and end of the last validity, if it has a schedule (which restricts it to its active times).
    A validity without schedule is a single continuous time range and keeps its own start and end, as the
    overall times would extend it. If there is no overall end time and the last validity lasts until the capped end
    of an open-ended valid period (one without end), it has no endtime either, as its computed end is only an
    artefact of capping the expansion (see _capped_end). Returns an empty list if the periods are never active.
    """
    overall_start = _local(starttime) if starttime else None
    overall_end = _local(endtime) if endtime else None
    validities = _validities(valid_periods, exception_periods, overall_start, overall_end)
    if validities is None:
        return [{'starttime': starttime, 'endtime': endtime}]
    if not validities:
        return []

    original_strings: dict[datetime, str] = {}
    for original_string, local in ((starttime, overall_start), (endtime, overall_end)):
        if original_string and local:
            original_strings[local] = original_string
    for period in valid_periods or []:
        for key in ('startOfPeriod', 'endOfPeriod'):
            if period.get(key):
                original_strings.setdefault(_local(period[key]), period[key])

    converted = []
    for (start, end), converted_schedule in validities:
        validity: JsonDict = {'starttime': _iso_string(start, original_strings), 'endtime': _iso_string(end, original_strings)}
        if converted_schedule:
            validity['schedule'] = converted_schedule
        converted.append(validity)
    if starttime and 'schedule' in converted[0]:
        converted[0]['starttime'] = starttime
    if endtime and 'schedule' in converted[-1]:
        converted[-1]['endtime'] = endtime
    if not endtime and _ends_at_cap(validities[-1][0][1], valid_periods or [], overall_start):
        del converted[-1]['endtime']
    return converted


def _ends_at_cap(end: datetime, valid_periods: list[JsonDict], overall_start: datetime | None) -> bool:
    """
    Returns True if end is (close to) the capped end of an open-ended valid period, i.e. it is no real end but an
    artefact of capping the expansion (see _capped_end). As the last daily time range of a recurring period may end
    up to a week before the cap (e.g. for a period applicable on mondays only), a margin of MAX_CAP_MARGIN is used.
    """
    for period in valid_periods:
        period_start = _local(period['startOfPeriod']) if period.get('startOfPeriod') else overall_start
        if not period.get('endOfPeriod') and period_start is not None:
            if end >= _capped_end(period_start, LATEST_END) - MAX_CAP_MARGIN:
                return True
    return False


def has_ended_before(endtime: str | None, day: date) -> bool:
    """Returns True if endtime is before the start of day in LOCAL_TIMEZONE (an endtime without offset is
    interpreted as local time). Returns False if there is no endtime."""
    if not endtime:
        return False
    end = datetime.fromisoformat(endtime)
    start_of_day = datetime.combine(day, time(), tzinfo=LOCAL_TIMEZONE if end.tzinfo else None)
    return end < start_of_day


def convert(validity: JsonDict) -> list[JsonDict]:
    validity_time_specification: JsonDict = validity.get('validityTimeSpecification', {})
    return convert_periods(
        validity_time_specification.get('overallStartTime'),
        validity_time_specification.get('overallEndTime'),
        validity_time_specification.get('validPeriod'),
        validity_time_specification.get('exceptionPeriod'),
    )
