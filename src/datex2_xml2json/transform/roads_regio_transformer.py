import logging

from datex2_xml2json.util import JsonDict

from .base import SituationRecordTransformer

logger = logging.getLogger(__name__)

# Location types, which have a supplementaryPositionalDescription, in DATEXII v3 form (wrapping key) ...
SUPPLEMENTARY_POSITIONAL_DESCRIPTION_KEYS = {'locLinearLocation', 'locSingleRoadLinearLocation', 'locPointLocation'}
# ... and as DATEXII v2 type names, as used in lite JSON
SUPPLEMENTARY_POSITIONAL_DESCRIPTION_TYPES = {'Linear', 'Point'}


class RoadsRegioTransformer(SituationRecordTransformer):
    def __init__(self, path: str = 'payload/sitSituationPublication/situation/situationRecord') -> None:
        super().__init__(path)

    def _filter_empty_comments(self, situation_record: JsonDict) -> None:
        # Remove comments without value
        if 'generalPublicComment' in situation_record:
            comments = [
                c
                for c in situation_record['generalPublicComment']
                if len(c['comment']['values']) > 0 and c['comment']['values'][0].get('value') is not None
            ]
            situation_record['generalPublicComment'] = comments

    @staticmethod
    def _location_with_supplementary_positional_description(location_reference: JsonDict) -> JsonDict | None:
        """
        Returns the location of location_reference, if it is of a type that has a supplementaryPositionalDescription
        (i.e. a linear or point location, but neither an area nor a location group), else None.
        location_reference is either given in DATEXII v3 form, which wraps the location in a single key
        named after its type (e.g. {'locSingleRoadLinearLocation': {...}}), or, for the lite JSON, has the
        location's properties inline and its DATEXII v2 type name in 'type' (e.g. {'type': 'Linear', ...}).
        """
        if 'type' in location_reference:
            return location_reference if location_reference['type'] in SUPPLEMENTARY_POSITIONAL_DESCRIPTION_TYPES else None
        if len(location_reference) != 1:
            return None
        location_type, location = next(iter(location_reference.items()))
        if location_type not in SUPPLEMENTARY_POSITIONAL_DESCRIPTION_KEYS or not isinstance(location, dict):
            return None
        return location

    def _handle_originalNumberOfLanes(self, situation_record: JsonDict) -> None:
        """
        Moves originalNumberOfLanes from DATEXII v2 impact to
        DATEXII v3 supplementaryPositionalDescription/carriageway[0]/originalNumberOfLanes.
        """
        impact = situation_record.get('impact')
        if not isinstance(impact, dict):
            return
        originalNumberOfLanes = impact.pop('originalNumberOfLanes', None)
        if originalNumberOfLanes is None:
            return

        situation_record_id = situation_record.get('id', situation_record.get('idG'))
        location_reference = situation_record.get('locationReference') or {}
        location = self._location_with_supplementary_positional_description(location_reference)
        if location is None:
            logger.warning(
                'Could not move originalNumberOfLanes %s for situation record %s, as it has no linear or point location',
                originalNumberOfLanes,
                situation_record_id,
            )
            return

        supplementaryPositionalDescription = location.setdefault('supplementaryPositionalDescription', {})
        carriageways = supplementaryPositionalDescription.get('carriageway') or []
        if not carriageways:
            # carriageway is mandatory for a DATEXII v3 Carriageway. Lite JSON keeps enum values as plain strings.
            carriageway: str | JsonDict = 'unspecifiedCarriageway'
            if 'type' not in location_reference:
                carriageway = {'value': carriageway}
            supplementaryPositionalDescription['carriageway'] = [
                {'carriageway': carriageway, 'originalNumberOfLanes': originalNumberOfLanes}
            ]
        elif len(carriageways) == 1:
            carriageways[0]['originalNumberOfLanes'] = originalNumberOfLanes
        else:
            logger.warning(
                'Could not move originalNumberOfLanes %s for situation record %s, as its carriageway is ambiguous',
                originalNumberOfLanes,
                situation_record_id,
            )

    def _fix_missing_linearElement(self, situation_record: JsonDict) -> None:
        # BEMaS
        # Expectation:
        # locationGroup/
        #   linearExtended/gmlLineString/roadInformation
        # .  linearWithinLinearElement[0]/linearElement
        # Result:
        #  linearElement/locLinearElementByLineString/
        # .   gmlLineString/locGmlLineString
        # .   roadNumber
        # .   roadName
        locationGroup = situation_record.get('locationReference', {}).get('locSingleRoadLinearLocation', {})
        linearWithinLinearElements = locationGroup.get('linearWithinLinearElement', [])
        if len(linearWithinLinearElements) == 1:
            if 'linearElement' not in linearWithinLinearElements[0]:
                linearWithinLinearElements[0]['linearElement'] = {}

    def process_situation_record(self, situation_record: JsonDict) -> None:
        self._fix_missing_linearElement(situation_record)
        self._handle_originalNumberOfLanes(situation_record)
        self._filter_empty_comments(situation_record)
