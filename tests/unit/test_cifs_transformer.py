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
