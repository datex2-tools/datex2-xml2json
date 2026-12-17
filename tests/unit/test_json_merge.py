import json
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from datex2_xml2json.merge import merge_json_files


def _write(path: Path, content: Any) -> Path:
    path.write_text(json.dumps(content), encoding='utf-8')
    return path


def _files_in(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir())


def test_arrays_are_concatenated_and_other_properties_taken_from_first_file(tmp_path: Path) -> None:
    first = _write(tmp_path / 'a.geojson', {'type': 'FeatureCollection', 'name': 'a', 'features': [{'id': 1}, {'id': 2}]})
    second = _write(tmp_path / 'b.geojson', {'type': 'FeatureCollection', 'name': 'b', 'features': [{'id': 3}]})
    output = tmp_path / 'out' / 'merged.geojson'

    count = merge_json_files([first, second], output)

    assert count == 3
    assert json.loads(output.read_text()) == {'type': 'FeatureCollection', 'name': 'a', 'features': [{'id': 1}, {'id': 2}, {'id': 3}]}
    assert _files_in(output.parent) == ['merged.geojson']


def test_explicit_array_property_allows_further_array_properties(tmp_path: Path) -> None:
    first = _write(tmp_path / 'a.json', {'incidents': [{'id': 'a'}], 'tags': ['x']})
    second = _write(tmp_path / 'b.json', {'incidents': [{'id': 'b'}], 'tags': ['y']})
    output = tmp_path / 'merged.json'

    merge_json_files([first, second], output, array_property='incidents')

    assert json.loads(output.read_text()) == {'incidents': [{'id': 'a'}, {'id': 'b'}], 'tags': ['x']}


def test_glob_patterns_are_expanded_in_pattern_order_and_sorted_per_pattern(tmp_path: Path) -> None:
    _write(tmp_path / 'b.json', {'incidents': [{'id': 'b'}]})
    _write(tmp_path / 'a.json', {'incidents': [{'id': 'a'}]})
    (tmp_path / 'sub').mkdir()
    _write(tmp_path / 'sub' / 'c.json', {'incidents': [{'id': 'c'}]})
    output = tmp_path / 'out' / 'merged.json'

    count = merge_json_files([f'{tmp_path}/sub/*.json', f'{tmp_path}/*.json'], output)

    assert count == 3
    assert json.loads(output.read_text()) == {'incidents': [{'id': 'c'}, {'id': 'a'}, {'id': 'b'}]}


def test_recursive_glob_pattern_and_files_matched_by_several_patterns_are_merged_once(tmp_path: Path) -> None:
    _write(tmp_path / 'a.json', {'incidents': [{'id': 'a'}]})
    (tmp_path / 'sub').mkdir()
    _write(tmp_path / 'sub' / 'b.json', {'incidents': [{'id': 'b'}]})
    output = tmp_path / 'out' / 'merged.json'

    count = merge_json_files([tmp_path / 'sub' / 'b.json', f'{tmp_path}/**/*.json'], output)

    assert count == 2
    assert json.loads(output.read_text()) == {'incidents': [{'id': 'b'}, {'id': 'a'}]}


def test_pattern_matching_no_file_raises_and_leaves_output_unchanged(tmp_path: Path) -> None:
    first = _write(tmp_path / 'a.json', {'incidents': [{'id': 'new'}]})
    output = _write(tmp_path / 'merged.json', {'incidents': [{'id': 'old'}]})

    with pytest.raises(FileNotFoundError, match='No file matches'):
        merge_json_files([first, f'{tmp_path}/missing/*.json'], output)

    assert json.loads(output.read_text()) == {'incidents': [{'id': 'old'}]}


def test_missing_literal_path_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match='No such file'):
        merge_json_files([tmp_path / 'missing.json'], tmp_path / 'merged.json')


@pytest.mark.parametrize('as_path', [True, False])
def test_file_name_with_glob_metacharacters_is_taken_literally(tmp_path: Path, as_path: bool) -> None:
    literal = _write(tmp_path / 'region[1].json', {'incidents': [{'id': 'literal'}]})
    _write(tmp_path / 'region1.json', {'incidents': [{'id': 'glob match'}]})
    output = tmp_path / 'out' / 'merged.json'

    merge_json_files([literal if as_path else str(literal)], output)

    assert json.loads(output.read_text()) == {'incidents': [{'id': 'literal'}]}


def test_output_file_matched_by_pattern_is_not_merged_into_itself(tmp_path: Path) -> None:
    _write(tmp_path / 'a.json', {'incidents': [{'id': 'a'}]})
    output = tmp_path / 'merged.json'

    for _ in range(2):
        count = merge_json_files([f'{tmp_path}/*.json'], output)

    assert count == 1
    assert json.loads(output.read_text()) == {'incidents': [{'id': 'a'}]}


def test_existing_output_file_is_replaced(tmp_path: Path) -> None:
    output = _write(tmp_path / 'merged.json', {'incidents': [{'id': 'old'}]})

    merge_json_files([_write(tmp_path / 'a.json', {'incidents': [{'id': 'new'}]})], output)

    assert json.loads(output.read_text()) == {'incidents': [{'id': 'new'}]}


@pytest.mark.parametrize(
    ('contents', 'array_property', 'message'),
    [
        ([], None, 'No input files given'),
        ([['not', 'an', 'object']], None, 'does not contain a JSON object'),
        ([{'type': 'FeatureCollection'}], None, 'exactly one top level array property'),
        ([{'a': [], 'b': []}], None, 'exactly one top level array property'),
        ([{'incidents': []}, {'features': []}], None, 'has no top level array property incidents'),
        ([{'incidents': []}], 'features', 'has no top level array property features'),
    ],
)
def test_invalid_input_leaves_output_unchanged(tmp_path: Path, contents: list[Any], array_property: str | None, message: str) -> None:
    inputs = [_write(tmp_path / f'in{i}.json', content) for i, content in enumerate(contents)]
    output = _write(tmp_path / 'merged.json', {'incidents': [{'id': 'old'}]})

    with pytest.raises(ValueError, match=message):
        merge_json_files(inputs, output, array_property=array_property)

    assert json.loads(output.read_text()) == {'incidents': [{'id': 'old'}]}
    assert _files_in(tmp_path) == sorted([p.name for p in inputs] + ['merged.json'])


def test_failure_while_writing_removes_temporary_file_and_leaves_output_unchanged(tmp_path: Path) -> None:
    first = _write(tmp_path / 'a.json', {'incidents': [{'id': 'new'}]})
    output = _write(tmp_path / 'merged.json', {'incidents': [{'id': 'old'}]})

    with mock.patch('datex2_xml2json.merge.json.dump', side_effect=OSError('disk full')):
        with pytest.raises(OSError, match='disk full'):
            merge_json_files([first], output)

    assert json.loads(output.read_text()) == {'incidents': [{'id': 'old'}]}
    assert _files_in(tmp_path) == ['a.json', 'merged.json']
