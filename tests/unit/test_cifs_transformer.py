from datetime import date
from typing import Any

import pytest

from datex2_xml2json.transform import CifsTransformer


def test_post_transform() -> None:
    transformer = CifsTransformer()
    incidents = {
        'incidents': [
            {'id': '1487640-1487641-1487644-3508083', 'type': 'HAZARD'},
            {
                'id': '1487640-1487641-1487644-3508083-sperrung',
                'type': 'ROAD_CLOSED',
                'geometry': {'type': 'LineString', 'coordinates': [[8.110721, 47.606249], [8.110684, 47.60628]]},
            },
        ]
    }
    expected = {
        'incidents': [
            {
                'id': '1487640-1487641-1487644-3508083-sperrung',
                'type': 'ROAD_CLOSED',
                'polyline': '47.606249 8.110721 47.60628 8.110684',
            },
        ]
    }
    actual = transformer.post_transform(incidents)
    assert expected == actual


testdata = [
    (['HAZARD', None], ['ROAD_CLOSED', None], ['ROAD_CLOSED', None]),
    (['HAZARD', 'HAZARD_ON_ROAD_CONSTRUCTION'], ['HAZARD', None], ['HAZARD', 'HAZARD_ON_ROAD_CONSTRUCTION']),
    (['ACCIDENT', 'ACCIDENT_MINOR'], ['CHIT_CHAT', None], ['ACCIDENT', 'ACCIDENT_MINOR']),
    (['JAM', 'JAM_HEAVY_TRAFFIC'], ['CHIT_CHAT', None], ['JAM', 'JAM_HEAVY_TRAFFIC']),
]


@pytest.mark.parametrize(
    'type_subtype_first_situation_record,type_subtype_second_situation_record,expected_type_subtype_after_merge', testdata
)
def test_most_specific_type_and_subtype_is_retained_on_merge(
    type_subtype_first_situation_record: list[Any],
    type_subtype_second_situation_record: list[Any],
    expected_type_subtype_after_merge: list[Any],
) -> None:
    transformer = CifsTransformer()

    first_sr = {
        'id': '1487640-1487641-1487644-3508083',
        'type': type_subtype_first_situation_record[0],
        'subtype': type_subtype_first_situation_record[1],
        'geometry': {'type': 'LineString', 'coordinates': [[8.110721, 47.606249], [8.110684, 47.60628]]},
    }
    second_sr = {
        'id': '1487640-1487641-1487644-3508083-sperrung',
        'type': type_subtype_second_situation_record[0],
        'cause': '1487640-1487641-1487644-3508083',
        'subtype': type_subtype_second_situation_record[1],
        'geometry': {'type': 'LineString', 'coordinates': [[8.110721, 47.606249], [8.110684, 47.60628]]},
    }
    incidents = {
        'incidents': [
            first_sr,
            second_sr,
        ]
    }
    actual = transformer.post_transform(incidents)
    retained_sr = actual['incidents'][0]

    assert expected_type_subtype_after_merge == [retained_sr['type'], retained_sr.get('subtype')]


def test_post_transform_splits_incident_with_differing_schedules() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))
    incidents = {
        'incidents': [
            {
                'id': '1487640-1487641-1487644-3508083',
                'type': 'ROAD_CLOSED',
                'starttime': '2026-12-07T07:00:00+01:00',
                'endtime': '2026-12-18T18:00:00+01:00',
                'validPeriods': [
                    {
                        'startOfPeriod': '2026-12-07T07:00:00+01:00',
                        'endOfPeriod': '2026-12-11T19:00:00+01:00',
                        'recurringTimePeriodOfDay': [
                            {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '07:00:00', 'endTimeOfPeriod': '19:00:00'}
                        ],
                    },
                    {
                        'startOfPeriod': '2026-12-14T08:00:00+01:00',
                        'endOfPeriod': '2026-12-18T18:00:00+01:00',
                        'recurringTimePeriodOfDay': [
                            {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '18:00:00'}
                        ],
                    },
                ],
                'geometry': {'type': 'Point', 'coordinates': [8.110721, 47.606249]},
            },
        ]
    }

    actual = transformer.post_transform(incidents)['incidents']

    assert [(incident['id'], incident['starttime'], incident['endtime']) for incident in actual] == [
        ('1487640-1487641-1487644-3508083.v01', '2026-12-07T07:00:00+01:00', '2026-12-11T19:00:00+01:00'),
        ('1487640-1487641-1487644-3508083.v02', '2026-12-14T08:00:00+01:00', '2026-12-18T18:00:00+01:00'),
    ]
    assert actual[0]['schedule']['monday'] == '07:00-19:00'
    assert actual[1]['schedule']['monday'] == '08:00-18:00'
    assert all('validPeriods' not in incident and 'polyline' in incident for incident in actual)


def test_post_transform_omits_incidents_ended_before_given_date() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 11))
    geometry = {'type': 'Point', 'coordinates': [8.110721, 47.606249]}
    incidents = {
        'incidents': [
            {'id': 'a.1', 'type': 'HAZARD', 'endtime': '2026-12-10T23:59:00+01:00', 'geometry': geometry},
            {'id': 'b.1', 'type': 'HAZARD', 'endtime': '2026-12-11T00:00:00+01:00', 'geometry': geometry},
            {'id': 'c.1', 'type': 'HAZARD', 'geometry': geometry},
        ]
    }

    actual = transformer.post_transform(incidents)['incidents']

    assert [incident['id'] for incident in actual] == ['b.1', 'c.1']


def test_post_transform_omits_ended_validities_of_split_incident() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 12))
    incidents = {
        'incidents': [
            {
                'id': 'a.1',
                'type': 'ROAD_CLOSED',
                'starttime': '2026-12-07T07:00:00+01:00',
                'endtime': '2026-12-18T18:00:00+01:00',
                'validPeriods': [
                    {
                        'startOfPeriod': '2026-12-07T07:00:00+01:00',
                        'endOfPeriod': '2026-12-11T19:00:00+01:00',
                        'recurringTimePeriodOfDay': [
                            {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '07:00:00', 'endTimeOfPeriod': '19:00:00'}
                        ],
                    },
                    {
                        'startOfPeriod': '2026-12-14T08:00:00+01:00',
                        'endOfPeriod': '2026-12-18T18:00:00+01:00',
                        'recurringTimePeriodOfDay': [
                            {'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '18:00:00'}
                        ],
                    },
                ],
                'geometry': {'type': 'Point', 'coordinates': [8.110721, 47.606249]},
            },
        ]
    }

    actual = transformer.post_transform(incidents)['incidents']

    assert [incident['id'] for incident in actual] == ['a.1.v02']


def _incident(incident_id: str, coordinates: list[list[float]], **properties: Any) -> dict[str, Any]:
    return {
        'id': incident_id,
        'type': 'ROAD_CLOSED',
        'direction': 'ONE_DIRECTION',
        'endtime': '2026-12-18T18:00:00+01:00',
        'geometry': {'type': 'LineString', 'coordinates': coordinates},
        **properties,
    }


def test_incidents_with_reversed_geometry_are_merged_to_both_directions() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))
    forward = [[8.1, 47.6], [8.2, 47.7], [8.3, 47.8]]
    incidents = {
        'incidents': [
            _incident('a.1', forward, creationtime='2026-12-02T10:00:00+01:00', updatetime='2026-12-03T10:00:00+01:00'),
            _incident('b.1', forward[::-1], creationtime='2026-12-01T10:00:00+01:00', updatetime='2026-12-04T10:00:00+01:00'),
        ]
    }

    actual = transformer.post_transform(incidents)['incidents']

    assert actual == [
        {
            'id': 'a.1',
            'type': 'ROAD_CLOSED',
            'direction': 'BOTH_DIRECTIONS',
            'endtime': '2026-12-18T18:00:00+01:00',
            'creationtime': '2026-12-01T10:00:00+01:00',
            'updatetime': '2026-12-04T10:00:00+01:00',
            'polyline': '47.6 8.1 47.7 8.2 47.8 8.3',
        }
    ]


@pytest.mark.parametrize(
    ('first', 'second'),
    [
        # same direction
        (_incident('a.1', [[8.1, 47.6], [8.2, 47.7]]), _incident('b.1', [[8.1, 47.6], [8.2, 47.7]])),
        # reversed geometry, but other properties differ
        (_incident('a.1', [[8.1, 47.6], [8.2, 47.7]]), _incident('b.1', [[8.2, 47.7], [8.1, 47.6]], subtype='ROAD_CLOSED_CONSTRUCTION')),
        # points have no direction
        (
            {**_incident('a.1', []), 'geometry': {'type': 'Point', 'coordinates': [8.1, 47.6]}},
            {**_incident('b.1', []), 'geometry': {'type': 'Point', 'coordinates': [8.1, 47.6]}},
        ),
    ],
)
def test_incidents_are_not_merged_without_reversed_geometry(first: dict[str, Any], second: dict[str, Any]) -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))

    actual = transformer.post_transform({'incidents': [first, second]})['incidents']

    assert [(incident['id'], incident['direction']) for incident in actual] == [('a.1', 'ONE_DIRECTION'), ('b.1', 'ONE_DIRECTION')]


def test_incidents_with_mixed_offset_times_are_merged() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))
    forward = [[8.1, 47.6], [8.2, 47.7]]
    incidents = {
        'incidents': [
            _incident('a.1', forward, creationtime='2026-12-01T10:00:00+01:00', updatetime='2026-12-03T10:00:00'),
            _incident('b.1', forward[::-1], creationtime='2026-12-01T09:30:00', updatetime='2026-12-03T09:30:00Z'),
        ]
    }

    actual = transformer.post_transform(incidents)['incidents']

    assert [(i['id'], i['direction'], i['creationtime'], i['updatetime']) for i in actual] == [
        ('a.1', 'BOTH_DIRECTIONS', '2026-12-01T09:30:00', '2026-12-03T09:30:00Z')
    ]


def test_never_active_incident_is_omitted() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))
    period = {'startOfPeriod': '2026-12-14T00:00:00+01:00', 'endOfPeriod': '2026-12-16T00:00:00+01:00'}
    incident = _incident('a.1', [[8.1, 47.6], [8.2, 47.7]], validPeriods=[period], exceptionPeriods=[period])

    assert transformer.post_transform({'incidents': [incident]})['incidents'] == []


def test_starttime_is_derived_from_periods_without_overall_start_time() -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))
    valid_periods = [
        {
            'startOfPeriod': '2026-12-14T08:00:00+01:00',
            'endOfPeriod': '2026-12-18T16:00:00+01:00',
            'recurringTimePeriodOfDay': [{'type': 'TimePeriodByHour', 'startTimeOfPeriod': '08:00:00', 'endTimeOfPeriod': '16:00:00'}],
        }
    ]
    incident = _incident('a.1', [[8.1, 47.6], [8.2, 47.7]], validPeriods=valid_periods)

    actual = transformer.post_transform({'incidents': [incident]})['incidents']

    assert [(i['starttime'], i['endtime']) for i in actual] == [('2026-12-14T08:00:00+01:00', '2026-12-18T18:00:00+01:00')]


@pytest.mark.parametrize('properties', [{'updatetime': 'garbage'}, {'creationtime': '2026-12-31T24:00:00Z'}, {'endtime': 'garbage'}])
def test_incident_with_invalid_timestamp_is_omitted_only(properties: dict[str, str]) -> None:
    transformer = CifsTransformer(ended_before=date(2026, 12, 1))
    incidents = {
        'incidents': [
            _incident('a.1', [[8.1, 47.6], [8.2, 47.7]]),
            _incident('b.1', [[9.1, 48.6], [9.2, 48.7]], **properties),
            _incident('c.1', [[7.1, 46.6], [7.2, 46.7]]),
        ]
    }

    actual = transformer.post_transform(incidents)['incidents']

    assert [incident['id'] for incident in actual] == ['a.1', 'c.1']
