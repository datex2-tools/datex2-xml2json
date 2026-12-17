import logging

import pytest

from datex2_xml2json.transform import RoadsRegioTransformer
from datex2_xml2json.util import JsonDict

V3_PATH = 'payload/sitSituationPublication/situation/situationRecord'
LITE_PATH = 'payload/situation/situationRecord'


def _v3_publication(location_reference: JsonDict, overall_situation: JsonDict | None = None) -> JsonDict:
    situation: JsonDict = {
        'situationRecord': [
            {'sitMaintenanceWorks': {'id': 'r1', 'impact': {'originalNumberOfLanes': 2}, 'locationReference': location_reference}}
        ]
    }
    if overall_situation is not None:
        situation['sitSituationExtensionG'] = {'situationExtended': {'overallSituation': overall_situation}}
    return {'payload': {'sitSituationPublication': {'situation': [situation]}}}


def _v3_record(publication: JsonDict) -> JsonDict:
    record: JsonDict = publication['payload']['sitSituationPublication']['situation'][0]['situationRecord'][0]['sitMaintenanceWorks']
    return record


def _transform_v3(location_reference: JsonDict) -> JsonDict:
    return _v3_record(RoadsRegioTransformer(V3_PATH).transform(_v3_publication(location_reference)))


def test_originalNumberOfLanes_is_moved_to_existing_single_carriageway() -> None:
    record = _transform_v3(
        {
            'locSingleRoadLinearLocation': {
                'supplementaryPositionalDescription': {'carriageway': [{'carriageway': {'value': 'mainCarriageway'}}]}
            }
        }
    )

    assert record['impact'] == {}
    assert record['locationReference']['locSingleRoadLinearLocation']['supplementaryPositionalDescription']['carriageway'] == [
        {'carriageway': {'value': 'mainCarriageway'}, 'originalNumberOfLanes': 2}
    ]


@pytest.mark.parametrize(
    'location',
    [
        {},
        {'supplementaryPositionalDescription': {'lengthAffected': 100.0}},
        {'supplementaryPositionalDescription': {'carriageway': []}},
    ],
)
def test_originalNumberOfLanes_is_moved_to_new_unspecified_carriageway(location: JsonDict) -> None:
    record = _transform_v3({'locSingleRoadLinearLocation': location})

    assert record['locationReference']['locSingleRoadLinearLocation']['supplementaryPositionalDescription']['carriageway'] == [
        {'carriageway': {'value': 'unspecifiedCarriageway'}, 'originalNumberOfLanes': 2}
    ]


@pytest.mark.parametrize('location_key', ['locPointLocation', 'locLinearLocation'])
def test_originalNumberOfLanes_is_moved_for_point_and_linear_location(location_key: str) -> None:
    record = _transform_v3({location_key: {}})

    assert record['locationReference'][location_key]['supplementaryPositionalDescription']['carriageway'] == [
        {'carriageway': {'value': 'unspecifiedCarriageway'}, 'originalNumberOfLanes': 2}
    ]


def test_originalNumberOfLanes_is_moved_in_lite_form() -> None:
    publication = {
        'payload': {
            'situation': [
                {
                    'situationRecord': [
                        {'id': 'r1', 'impact': {'originalNumberOfLanes': 3}, 'locationReference': {'type': 'Linear'}},
                    ]
                }
            ]
        }
    }

    record = RoadsRegioTransformer(LITE_PATH).transform(publication)['payload']['situation'][0]['situationRecord'][0]

    assert record['locationReference']['supplementaryPositionalDescription']['carriageway'] == [
        {'carriageway': {'value': 'unspecifiedCarriageway'}, 'originalNumberOfLanes': 3}
    ]


@pytest.mark.parametrize(
    'location_reference',
    [
        {
            'locSingleRoadLinearLocation': {
                'supplementaryPositionalDescription': {
                    'carriageway': [{'carriageway': {'value': 'mainCarriageway'}}, {'carriageway': {'value': 'exitSlipRoad'}}]
                }
            }
        },
        {'locLocationGroupByList': {'locationContainedInGroup': []}},
        {'type': 'NonOrderedLocationGroupByList'},
        {'locAreaLocation': {}},
        {'type': 'Area'},
        {'locLocationByReference': {}},
        {},
    ],
)
def test_originalNumberOfLanes_is_dropped_with_warning_if_it_can_not_be_moved(
    location_reference: JsonDict, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        record = _transform_v3(location_reference)

    assert record['impact'] == {}
    assert 'originalNumberOfLanes' not in str(record['locationReference'])
    assert 'Could not move originalNumberOfLanes 2 for situation record r1' in caplog.text


def test_originalNumberOfLanes_is_dropped_for_missing_locationReference(caplog: pytest.LogCaptureFixture) -> None:
    publication = _v3_publication({})
    del _v3_record(publication)['locationReference']

    with caplog.at_level(logging.WARNING):
        record = _v3_record(RoadsRegioTransformer(V3_PATH).transform(publication))

    assert record['impact'] == {}
    assert 'Could not move originalNumberOfLanes 2 for situation record r1' in caplog.text
