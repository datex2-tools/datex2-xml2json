import glob
import json
from argparse import ArgumentParser
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import geoparquet_io as gpio

from .util import JsonDict, atomic_write


def _array_property(json_file: Path, content: Any, array_property: str | None) -> str:
    """Returns the name of content's top level array property, which must be array_property, if given."""
    if not isinstance(content, dict):
        raise ValueError(f'{json_file} does not contain a JSON object')
    if array_property is not None:
        if not isinstance(content.get(array_property), list):
            raise ValueError(f'{json_file} has no top level array property {array_property}')
        return array_property
    array_properties: list[str] = [key for key, value in content.items() if isinstance(value, list)]
    if len(array_properties) != 1:
        raise ValueError(f'{json_file} must have exactly one top level array property, but has {array_properties}')
    return array_properties[0]


def _expand_patterns(patterns: Iterable[str | Path], exclude: Path) -> list[Path]:
    """
    Expands glob patterns (supporting ** for recursive matching) to the paths of the matching files. Path objects
    and strings naming an existing file are taken literally, so file names containing glob metacharacters
    (e.g. 'region[1].json') are supported. The files matched by each pattern are sorted, the patterns' order is
    kept. A file matched by several patterns is only returned once, at its first position. The file exclude
    (compared by resolved path) is never returned. Raises FileNotFoundError if a pattern matches no file.
    """
    excluded = exclude.resolve()
    files: dict[Path, None] = {}
    for pattern in patterns:
        if isinstance(pattern, Path) or Path(pattern).is_file():
            if not Path(pattern).is_file():
                raise FileNotFoundError(f'No such file: {pattern}')
            matches = [str(pattern)]
        else:
            matches = sorted(match for match in glob.glob(pattern, recursive=True) if Path(match).is_file())
            if not matches:
                raise FileNotFoundError(f'No file matches {pattern}')
        files.update(dict.fromkeys(path for path in map(Path, matches) if path.resolve() != excluded))
    return list(files)


def merge_json_files(
    input_files: Iterable[str | Path], output_file: str | Path, array_property: str | None = None, indent: int | None = 2
) -> int:
    """
    Merges the JSON files matching the glob patterns input_files (e.g. 'feeds/*.json', '**' matches recursively;
    Path objects and existing file names are taken literally; output_file itself is skipped, if matched),
    each containing an object with a top level array property (e.g. incidents of CIFS feeds or features of GeoJSON
    FeatureCollections), into output_file, which contains the concatenated array elements (in the order of
    input_files, files matching the same pattern sorted by path, each file only once) and all other top level
    properties of the first input file.

    If array_property is None, each file must have exactly one top level array property, which must have the same
    name in all files.

    output_file is written via atomic_write, so it is either replaced as a whole or, if merging fails, left unchanged.

    Returns the number of merged array elements. Raises ValueError if no input files are given or an input file
    has not the expected structure, and FileNotFoundError if a pattern matches no file.
    """
    merged: JsonDict | None = None
    for input_file in _expand_patterns(input_files, exclude=Path(output_file)):
        with open(input_file, encoding='utf-8') as f:
            content = json.load(f)
        file_array_property = _array_property(input_file, content, array_property)
        if merged is None:
            array_property = file_array_property
            merged = {**content, array_property: list(content[array_property])}
        else:
            merged[file_array_property].extend(content[file_array_property])

    if merged is None or array_property is None:
        raise ValueError('No input files given')

    with atomic_write(output_file) as f:
        json.dump(merged, f, indent=indent)

    return len(merged[array_property])


def merge_partition(partion: str, outfile: str) -> None:
    """
    merge_partition reads all parquet files from a given partition (e.g. directory), merges them
    and writes them to geoparquet file `outfile`.

    Note: OGC_FID and index column are removed
    """

    # Read all partitions
    table = gpio.read_partition(partion)
    column_name = 'OGC_FID'
    index = table.schema.get_field_index(column_name)

    if index != -1:
        table._table = table._table.remove_column(index)
    table.write(outfile)


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('partition', help='Partition (e.g. directory) of parquet files to merge')
    parser.add_argument(
        '-o',
        '--outfile',
        help='Path of merged parquet file',
        default='merged.parquet',
    )

    args = parser.parse_args()

    merge_partition(
        args.partition,
        args.outfile,
    )
