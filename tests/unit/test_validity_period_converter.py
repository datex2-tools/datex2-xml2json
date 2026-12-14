from datetime import date, datetime, time, timedelta
from typing import Any

from datex2_xml2json.transform.validity_period_converter import WEEKDAYS, convert, convert_periods, schedule


def test_overall_period_only() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-02-23T05:00:00.000+01:00',
            'overallEndTime': '2026-02-28T22:00:00.000+01:00',
        },
    }

    expected = {
        'starttime': '2026-02-23T05:00:00.000+01:00',
        'endtime': '2026-02-28T22:00:00.000+01:00',
    }

    actual = convert(validity)

    assert [expected] == actual


def test_with_validPeriods_outside_overallPeriod() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-12-20T00:00:00.000+01:00',
            'overallEndTime': '2026-12-28T00:00:00.000+01:00',
            'validPeriod': [
                {
                    'recurringTimePeriodOfDay': [
                        {
                            'type': 'TimePeriodByHour',
                            'startTimeOfPeriod': '08:00:00.000+01:00',
                            'endTimeOfPeriod': '16:00:00.000+01:00',
                        }
                    ],
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday']}},
                    ],
                    'startOfPeriod': '2026-12-01T08:00:00.000+01:00',
                    'endOfPeriod': '2026-12-13T16:00:00.000+01:00',
                },
                {
                    'recurringTimePeriodOfDay': [
                        {
                            'type': 'TimePeriodByHour',
                            'startTimeOfPeriod': '10:00:00.000+01:00',
                            'endTimeOfPeriod': '12:00:00.000+01:00',
                        }
                    ],
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday']}},
                    ],
                    'startOfPeriod': '2026-12-14T08:00:00.000+01:00',
                },
            ],
        },
    }

    # Only monday 2026-12-21 10:00-12:00 of the second period lies within the overall period
    expected = [{'starttime': '2026-12-21T10:00:00+01:00', 'endtime': '2026-12-21T12:00:00+01:00'}]

    actual = convert(validity)

    assert expected == actual


def test_with_recurringTimePeriodOfDay() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-02-23T05:00:00.000+01:00',
            'overallEndTime': '2026-02-28T22:00:00.000+01:00',
            'validPeriod': [
                {
                    'recurringTimePeriodOfDay': [
                        {
                            'type': 'TimePeriodByHour',
                            'startTimeOfPeriod': '05:00:00.000+01:00',
                            'endTimeOfPeriod': '22:00:00.000+01:00',
                        }
                    ],
                    'startOfPeriod': '2026-02-23T05:00:00.000+01:00',
                    'endOfPeriod': '2026-02-28T22:00:00.000+01:00',
                }
            ],
        },
    }

    expected = {
        'starttime': '2026-02-23T05:00:00.000+01:00',
        'endtime': '2026-02-28T22:00:00.000+01:00',
        'schedule': {
            'monday': '05:00-22:00',
            'tuesday': '05:00-22:00',
            'wednesday': '05:00-22:00',
            'thursday': '05:00-22:00',
            'friday': '05:00-22:00',
            'saturday': '05:00-22:00',
        },
    }

    actual = convert(validity)

    assert [expected] == actual


def test_overnight_period_is_split_at_midnight() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-02-23T20:00:00.000+01:00',
            'endOfPeriod': '2026-02-28T05:00:00.000+01:00',
            'recurringTimePeriodOfDay': [
                {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '20:00:00.000+01:00', 'endTimeOfPeriod': '05:00:00.000+01:00'}
            ],
        }
    ]

    assert schedule(valid_periods, None) == {
        'monday': '20:00-23:59',
        'tuesday': '00:00-05:00,20:00-23:59',
        'wednesday': '00:00-05:00,20:00-23:59',
        'thursday': '00:00-05:00,20:00-23:59',
        'friday': '00:00-05:00,20:00-23:59',
        'saturday': '00:00-05:00',
    }


def test_applicable_days_restrict_schedule() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-11-09T00:00:00.000+01:00',
            'endOfPeriod': '2026-11-29T23:59:00.000+01:00',
            'recurringDayWeekMonthPeriod': [
                {'comDayWeekMonth': {'applicableDay': ['monday', 'tuesday']}},
                {'comDayWeekMonth': {'applicableDay': ['friday']}},
            ],
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '17:00:00'}],
        }
    ]

    assert schedule(valid_periods, None) == {'monday': '08:00-17:00', 'tuesday': '08:00-17:00', 'friday': '08:00-17:00'}


def test_applicable_days_restrict_schedule_first_and_last_day_differing_hours() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-11-09T09:00:00.000+01:00',
            'overallEndTime': '2026-11-29T16:00:00.000+01:00',
            'validPeriod': [
                {
                    'startOfPeriod': '2026-11-09T09:00:00.000+01:00',
                    'endOfPeriod': '2026-11-29T16:00:00.000+01:00',
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday', 'tuesday']}},
                        {'comDayWeekMonth': {'applicableDay': ['friday']}},
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '17:00:00'}
                    ],
                }
            ],
        },
    }

    expected = {
        'starttime': '2026-11-09T09:00:00.000+01:00',
        'endtime': '2026-11-29T16:00:00.000+01:00',
        'schedule': {'monday': '08:00-17:00', 'tuesday': '08:00-17:00', 'friday': '08:00-17:00'},
    }

    assert convert(validity) == [expected]


def test_no_schedule_without_recurring_periods() -> None:
    valid_periods = [{'startOfPeriod': '2026-12-07T20:00:00.000+01:00', 'endOfPeriod': '2026-12-08T00:00:00.000+01:00'}]

    assert schedule(valid_periods, None) is None
    assert schedule(None, None) is None


def test_periods_spanning_daylight_saving_time_change_use_local_time() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-03-27T00:00:00.000+01:00',
            'endOfPeriod': '2026-03-29T23:59:00.000+02:00',
            'recurringDayWeekMonthPeriod': [{'comDayWeekMonth': {'applicableDay': ['friday', 'saturday', 'sunday']}}],
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '20:00:00', 'endTimeOfPeriod': '23:59:59'}],
        }
    ]

    assert schedule(valid_periods, None) == {'friday': '20:00-23:59', 'saturday': '20:00-23:59', 'sunday': '20:00-23:59'}


def test_multiple_valid_periods_with_simple_periods() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallEndTime': '2026-12-11T05:00:00.000+01:00',
            'overallStartTime': '2026-12-07T20:00:00.000+01:00',
            'validPeriod': [
                {'endOfPeriod': '2026-12-08T00:00:00.000+01:00', 'startOfPeriod': '2026-12-07T20:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-08T05:00:00.000+01:00', 'startOfPeriod': '2026-12-08T00:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-09T00:00:00.000+01:00', 'startOfPeriod': '2026-12-08T20:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-09T05:00:00.000+01:00', 'startOfPeriod': '2026-12-09T00:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-10T00:00:00.000+01:00', 'startOfPeriod': '2026-12-09T20:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-10T05:00:00.000+01:00', 'startOfPeriod': '2026-12-10T00:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-11T00:00:00.000+01:00', 'startOfPeriod': '2026-12-10T20:00:00.000+01:00'},
                {'endOfPeriod': '2026-12-11T05:00:00.000+01:00', 'startOfPeriod': '2026-12-11T00:00:00.000+01:00'},
            ],
        },
    }

    expected = {
        'starttime': '2026-12-07T20:00:00.000+01:00',
        'endtime': '2026-12-11T05:00:00.000+01:00',
        'schedule': {
            'monday': '20:00-23:59',
            'tuesday': '00:00-05:00,20:00-23:59',
            'wednesday': '00:00-05:00,20:00-23:59',
            'thursday': '00:00-05:00,20:00-23:59',
            'friday': '00:00-05:00',
        },
    }

    assert convert(validity) == [expected]


def test_multiple_valid_periods_with_recurringDayWeekMonthPeriod() -> None:

    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallEndTime': '2026-12-13T00:00:00+01:00',
            'overallStartTime': '2026-11-11T00:00:00+01:00',
            'validPeriod': [
                {
                    'endOfPeriod': '2026-12-13T00:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [
                        {
                            'comDayWeekMonth': {
                                'applicableDay': ['wednesday', 'thursday', 'friday', 'saturday', 'sunday', 'monday', 'tuesday']
                            }
                        }
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'endTimeOfPeriod': '00:00:00', 'startTimeOfPeriod': '19:00:00'}
                    ],
                    'startOfPeriod': '2026-11-11T19:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-12-12T06:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [
                        {
                            'comDayWeekMonth': {
                                'applicableDay': ['wednesday', 'thursday', 'friday', 'saturday', 'sunday', 'monday', 'tuesday']
                            }
                        }
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'endTimeOfPeriod': '06:00:00', 'startTimeOfPeriod': '00:00:00'}
                    ],
                    'startOfPeriod': '2026-11-11T00:00:00+01:00',
                },
            ],
        },
    }

    expected = {
        'starttime': '2026-11-11T00:00:00+01:00',
        'endtime': '2026-12-13T00:00:00+01:00',
        'schedule': {
            'everyday': '00:00-06:00,19:00-23:59',
        },
    }
    assert convert(validity) == [expected]


def test_multiple_valid_periods_with_different_recurringDayWeekMonthPeriod() -> None:

    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-10-19T07:00:00+02:00',
            'overallEndTime': '2026-11-20T18:00:00+01:00',
            'validPeriod': [
                {
                    'startOfPeriod': '2026-10-19T07:00:00+02:00',
                    'endOfPeriod': '2026-10-23T19:00:00+02:00',
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']}}
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'endTimeOfPeriod': '19:00:00', 'startTimeOfPeriod': '07:00:00'}
                    ],
                },
                {
                    'startOfPeriod': '2026-11-09T08:00:00+01:00',
                    'endOfPeriod': '2026-11-20T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']}}
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'endTimeOfPeriod': '18:00:00', 'startTimeOfPeriod': '08:00:00'}
                    ],
                },
                {
                    'startOfPeriod': '2026-10-26T07:00:00+01:00',
                    'endOfPeriod': '2026-10-26T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                },
                {
                    'startOfPeriod': '2026-10-27T07:00:00+01:00',
                    'endOfPeriod': '2026-10-27T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                },
                {
                    'startOfPeriod': '2026-10-28T07:00:00+01:00',
                    'endOfPeriod': '2026-10-28T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                },
                {
                    'endOfPeriod': '2026-10-29T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-10-29T07:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-10-30T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-10-30T07:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-11-02T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-11-02T07:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-11-03T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-11-03T07:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-11-04T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-11-04T07:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-11-05T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-11-05T07:00:00+01:00',
                },
                {
                    'endOfPeriod': '2026-11-06T18:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [],
                    'startOfPeriod': '2026-11-06T07:00:00+01:00',
                },
            ],
        },
    }

    expected = [
        {
            'starttime': '2026-10-19T07:00:00+02:00',
            'endtime': '2026-10-23T19:00:00+02:00',
            'schedule': {
                'monday': '07:00-19:00',
                'tuesday': '07:00-19:00',
                'wednesday': '07:00-19:00',
                'thursday': '07:00-19:00',
                'friday': '07:00-19:00',
            },
        },
        {
            'starttime': '2026-10-26T07:00:00+01:00',
            'endtime': '2026-11-06T18:00:00+01:00',
            'schedule': {
                'monday': '07:00-18:00',
                'tuesday': '07:00-18:00',
                'wednesday': '07:00-18:00',
                'thursday': '07:00-18:00',
                'friday': '07:00-18:00',
            },
        },
        {
            'starttime': '2026-11-09T08:00:00+01:00',
            'endtime': '2026-11-20T18:00:00+01:00',
            'schedule': {
                'monday': '08:00-18:00',
                'tuesday': '08:00-18:00',
                'wednesday': '08:00-18:00',
                'thursday': '08:00-18:00',
                'friday': '08:00-18:00',
            },
        },
    ]

    assert convert(validity) == expected


def test_long_running_validity() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-12-07T08:00:00+01:00',
            'validPeriod': [
                {
                    'startOfPeriod': '2026-12-07T08:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']}}
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '17:00:00'}
                    ],
                }
            ],
        },
    }

    # Without endOfPeriod and overallEndTime, the period is open-ended, so the validity has no endtime
    assert convert(validity) == [
        {
            'starttime': '2026-12-07T08:00:00+01:00',
            'schedule': {
                'monday': '08:00-17:00',
                'tuesday': '08:00-17:00',
                'wednesday': '08:00-17:00',
                'thursday': '08:00-17:00',
                'friday': '08:00-17:00',
            },
        }
    ]


def test_exception_period_on_active_weekday_splits_validity() -> None:
    validity = {
        'validityStatus': 'definedByValidityTimeSpec',
        'validityTimeSpecification': {
            'overallStartTime': '2026-12-07T08:00:00+01:00',
            'overallEndTime': '2026-12-18T17:00:00+01:00',
            'validPeriod': [
                {
                    'startOfPeriod': '2026-12-07T08:00:00+01:00',
                    'endOfPeriod': '2026-12-18T17:00:00+01:00',
                    'recurringDayWeekMonthPeriod': [
                        {'comDayWeekMonth': {'applicableDay': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']}}
                    ],
                    'recurringTimePeriodOfDay': [
                        {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '17:00:00'}
                    ],
                }
            ],
            'exceptionPeriod': [{'startOfPeriod': '2026-12-09T00:00:00+01:00', 'endOfPeriod': '2026-12-10T00:00:00+01:00'}],
        },
    }

    # The exception day falls into the first week, where wednesday is not yet part of the weekly pattern.
    # So the first validity continues without wednesday until the next wednesday, which starts a new one.
    assert convert(validity) == [
        {
            'starttime': '2026-12-07T08:00:00+01:00',
            'endtime': '2026-12-15T17:00:00+01:00',
            'schedule': {'monday': '08:00-17:00', 'tuesday': '08:00-17:00', 'thursday': '08:00-17:00', 'friday': '08:00-17:00'},
        },
        {
            'starttime': '2026-12-16T08:00:00+01:00',
            'endtime': '2026-12-18T17:00:00+01:00',
            'schedule': {'wednesday': '08:00-17:00', 'thursday': '08:00-17:00', 'friday': '08:00-17:00'},
        },
    ]


def test_recurring_exception_period_removes_weekday() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-12-07T00:00:00+01:00',
            'endOfPeriod': '2026-12-20T00:00:00+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '06:00:00', 'endTimeOfPeriod': '20:00:00'}],
        }
    ]
    exception_periods = [
        {
            'startOfPeriod': '2026-12-07T00:00:00+01:00',
            'endOfPeriod': '2026-12-20T00:00:00+01:00',
            'recurringDayWeekMonthPeriod': [{'comDayWeekMonth': {'applicableDay': ['sunday']}}],
        }
    ]

    assert schedule(valid_periods, exception_periods) == {
        'monday': '06:00-20:00',
        'tuesday': '06:00-20:00',
        'wednesday': '06:00-20:00',
        'thursday': '06:00-20:00',
        'friday': '06:00-20:00',
        'saturday': '06:00-20:00',
    }


def test_periods_cancelled_by_exception_periods_are_never_active() -> None:
    period = {'startOfPeriod': '2026-12-14T00:00:00+01:00', 'endOfPeriod': '2026-12-16T00:00:00+01:00'}

    assert convert_periods('2026-12-14T00:00:00+01:00', '2026-12-16T00:00:00+01:00', [period], [period]) == []
    assert schedule([period], [period]) is None


def test_time_range_partly_within_period_is_cut() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-12-14T10:00:00+01:00',
            'endOfPeriod': '2026-12-14T23:00:00+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '09:00:00', 'endTimeOfPeriod': '15:00:00'}],
        }
    ]

    assert convert_periods('2026-12-14T10:00:00+01:00', '2026-12-14T23:00:00+01:00', valid_periods, None) == [
        {'starttime': '2026-12-14T10:00:00+01:00', 'endtime': '2026-12-14T15:00:00+01:00'}
    ]


def test_period_bounds_are_converted_to_local_time_but_times_of_day_are_local_already() -> None:
    # startOfPeriod is 08:30 and endOfPeriod 16:00 local time, while times of day are local times despite their offset
    valid_periods = [
        {
            'startOfPeriod': '2026-12-14T07:30:00Z',
            'endOfPeriod': '2026-12-18T15:00:00Z',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00Z', 'endTimeOfPeriod': '16:00:00Z'}],
        }
    ]

    assert convert_periods(None, None, valid_periods, None) == [
        {
            'starttime': '2026-12-14T07:30:00Z',
            'endtime': '2026-12-18T15:00:00Z',
            'schedule': {'monday': '08:30-16:00', **{day: '08:00-16:00' for day in WEEKDAYS[1:5]}},
        }
    ]


def test_exception_period_without_bounds_is_ignored() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-12-14T00:00:00+01:00',
            'endOfPeriod': '2026-12-19T00:00:00+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '16:00:00'}],
        }
    ]
    exception_periods = [{'recurringDayWeekMonthPeriod': [{'comDayWeekMonth': {'applicableDay': ['friday']}}]}]

    assert schedule(valid_periods, exception_periods) == {day: '08:00-16:00' for day in WEEKDAYS[:5]}


def test_open_ended_periods_do_not_overflow() -> None:
    valid_periods = [
        {
            'startOfPeriod': '9999-12-20T00:00:00+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '16:00:00'}],
        }
    ]

    assert convert_periods('9999-12-20T00:00:00+01:00', '9999-12-31T23:59:59+01:00', valid_periods, None) == [
        {'starttime': '9999-12-20T00:00:00+01:00', 'endtime': '9999-12-31T23:59:59+01:00', 'schedule': {'everyday': '08:00-16:00'}}
    ]


def test_long_periods_are_expanded_only_up_to_max_period_span() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-12-14T00:00:00+01:00',
            'endOfPeriod': '9999-12-31T23:59:59+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '16:00:00'}],
        }
    ]

    assert convert_periods('2026-12-14T00:00:00+01:00', '9999-12-31T23:59:59+01:00', valid_periods, None) == [
        {'starttime': '2026-12-14T00:00:00+01:00', 'endtime': '9999-12-31T23:59:59+01:00', 'schedule': {'everyday': '08:00-16:00'}}
    ]


def test_continuous_period_starting_during_the_day_is_not_split() -> None:
    valid_periods = [{'endOfPeriod': '2026-12-31T22:59:00Z'}]

    assert convert_periods('2025-05-21T12:38:10Z', None, valid_periods, None) == [
        {'starttime': '2025-05-21T12:38:10Z', 'endtime': '2026-12-31T22:59:00Z'}
    ]


def test_open_ended_explicit_period_has_no_endtime() -> None:
    assert convert_periods('2026-12-07T08:00:00+01:00', None, [{'startOfPeriod': '2026-12-07T08:00:00+01:00'}], None) == [
        {'starttime': '2026-12-07T08:00:00+01:00'}
    ]


def test_open_ended_exception_period_ends_validity() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-12-07T00:00:00+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '17:00:00'}],
        }
    ]
    exception_periods = [{'startOfPeriod': '2026-12-12T00:00:00+01:00'}]

    # The validity really ends on friday, so it keeps this end
    assert convert_periods('2026-12-07T00:00:00+01:00', None, valid_periods, exception_periods) == [
        {
            'starttime': '2026-12-07T00:00:00+01:00',
            'endtime': '2026-12-11T17:00:00+01:00',
            'schedule': {day: '08:00-17:00' for day in WEEKDAYS[:5]},
        }
    ]


def test_open_ended_period_on_single_weekday_has_no_endtime() -> None:
    valid_periods = [
        {
            'startOfPeriod': '2026-12-07T00:00:00+01:00',
            'recurringDayWeekMonthPeriod': [{'comDayWeekMonth': {'applicableDay': ['sunday']}}],
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '17:00:00'}],
        }
    ]

    assert convert_periods('2026-12-07T00:00:00+01:00', None, valid_periods, None) == [
        {'starttime': '2026-12-07T00:00:00+01:00', 'schedule': {'sunday': '08:00-17:00'}}
    ]


def _active_ranges(validities: list[dict[str, Any]]) -> dict[date, list[str]]:
    """
    Expands CIFS validities into the time ranges they are active per day (as HH:MM-HH:MM), i.e. the time ranges
    of each validity's schedule (or the whole day without schedule), cut to its starttime and endtime.
    Assumes all times have the same offset and no time range crosses midnight.
    """
    active: dict[date, list[str]] = {}
    for validity in validities:
        start = datetime.fromisoformat(validity['starttime']).replace(tzinfo=None)
        end = datetime.fromisoformat(validity['endtime']).replace(tzinfo=None)
        validity_schedule = validity.get('schedule')
        if validity_schedule and 'everyday' in validity_schedule:
            validity_schedule = dict.fromkeys(WEEKDAYS, validity_schedule['everyday'])
        day = start.date()
        while day <= end.date():
            if validity_schedule is None:
                time_ranges = ['00:00-23:59']
            else:
                time_ranges = (
                    validity_schedule.get(WEEKDAYS[day.weekday()], '').split(',') if WEEKDAYS[day.weekday()] in validity_schedule else []
                )
            for time_range in time_ranges:
                range_start, range_end = (datetime.combine(day, time.fromisoformat(t)) for t in time_range.split('-'))
                range_start, range_end = max(range_start, start), min(range_end, end)
                if range_start < range_end:
                    active.setdefault(day, []).append(f'{range_start:%H:%M}-{range_end:%H:%M}')
            day += timedelta(days=1)
    return active


def _daily_period(start: str, end: str) -> list[dict[str, Any]]:
    return [
        {
            'startOfPeriod': start,
            'endOfPeriod': end,
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '16:00:00'}],
        }
    ]


def test_partial_time_range_on_first_day_is_retained() -> None:
    # 2026-12-01 is a tuesday, the period starts within the daily time range 08:00-16:00
    valid_periods = _daily_period('2026-12-01T09:00:00+01:00', '2026-12-04T16:00:00+01:00')

    validities = convert_periods('2026-12-01T09:00:00+01:00', '2026-12-04T16:00:00+01:00', valid_periods, None)

    assert _active_ranges(validities) == {
        date(2026, 12, 1): ['09:00-16:00'],
        date(2026, 12, 2): ['08:00-16:00'],
        date(2026, 12, 3): ['08:00-16:00'],
        date(2026, 12, 4): ['08:00-16:00'],
    }


def test_partial_time_range_on_last_day_is_retained() -> None:
    # Same on the last day: the period ends within the daily time range 08:00-16:00
    valid_periods = _daily_period('2026-12-01T08:00:00+01:00', '2026-12-04T12:00:00+01:00')

    validities = convert_periods('2026-12-01T08:00:00+01:00', '2026-12-04T12:00:00+01:00', valid_periods, None)

    assert _active_ranges(validities) == {
        date(2026, 12, 1): ['08:00-16:00'],
        date(2026, 12, 2): ['08:00-16:00'],
        date(2026, 12, 3): ['08:00-16:00'],
        date(2026, 12, 4): ['08:00-12:00'],
    }


def test_partial_time_range_on_first_day_is_retained_with_earlier_overall_start() -> None:
    valid_periods = _daily_period('2026-12-01T09:00:00+01:00', '2026-12-04T16:00:00+01:00')

    validities = convert_periods('2026-12-01T00:00:00+01:00', '2026-12-04T16:00:00+01:00', valid_periods, None)

    assert _active_ranges(validities)[date(2026, 12, 1)] == ['09:00-16:00']


def test_partial_time_range_on_first_day_does_not_split_validity() -> None:
    # Over several weeks, the partial first tuesday must not lead to a separate validity per weekly pattern
    valid_periods = _daily_period('2026-12-01T09:00:00+01:00', '2026-12-18T16:00:00+01:00')

    validities = convert_periods('2026-12-01T09:00:00+01:00', '2026-12-18T16:00:00+01:00', valid_periods, None)

    assert len(validities) == 1
    active = _active_ranges(validities)
    assert active[date(2026, 12, 1)] == ['09:00-16:00']
    assert all(time_ranges == ['08:00-16:00'] for day, time_ranges in active.items() if day != date(2026, 12, 1))
    assert len(active) == 18


def test_time_range_cut_within_validity_is_not_extended() -> None:
    # An exception cuts wednesday 2026-12-09 at 12:00, the validity continues afterwards
    valid_periods = _daily_period('2026-12-07T08:00:00+01:00', '2026-12-18T16:00:00+01:00')
    exception_periods = [{'startOfPeriod': '2026-12-09T12:00:00+01:00', 'endOfPeriod': '2026-12-10T00:00:00+01:00'}]

    validities = convert_periods('2026-12-07T08:00:00+01:00', '2026-12-18T16:00:00+01:00', valid_periods, exception_periods)

    active = _active_ranges(validities)
    assert active[date(2026, 12, 9)] == ['08:00-12:00']
    assert all(time_ranges == ['08:00-16:00'] for day, time_ranges in active.items() if day != date(2026, 12, 9))
    assert len(active) == 12


def test_partial_time_range_on_first_day_with_earlier_overall_start_over_several_weeks() -> None:
    # The overall start before the period start must not make 08:00-09:00 on the first day active
    valid_periods = _daily_period('2026-12-01T09:00:00+01:00', '2026-12-18T16:00:00+01:00')

    validities = convert_periods('2026-12-01T00:00:00+01:00', '2026-12-18T16:00:00+01:00', valid_periods, None)

    active = _active_ranges(validities)
    assert active[date(2026, 12, 1)] == ['09:00-16:00']
    assert all(time_ranges == ['08:00-16:00'] for day, time_ranges in active.items() if day != date(2026, 12, 1))
    assert len(active) == 18
