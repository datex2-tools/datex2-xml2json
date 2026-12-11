from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import as_file, files
from pathlib import Path

import jsonata

from datex2_xml2json.util import JsonDict

from .base import AbstractTransformer


@contextmanager
def expression_file_path(expression_name: str) -> Iterator[Path]:
    """
    Yields a filesystem path to expression_name file.

    The path is only valid inside the with block. If the package is imported from a zip file, the whole
    expressions directory is extracted temporarily, as schemas reference sibling files via relative paths.
    """
    with as_file(files('datex2_xml2json').joinpath('transform/expressions')) as expression_dir:
        yield expression_dir / Path(expression_name).with_suffix('.jsonata')


class JsonataTransformer(AbstractTransformer):
    def __init__(self, jsonata_expression: str) -> None:
        self.jsonata_expr = jsonata.Jsonata(jsonata_expression)

    def transform(self, a_dict: JsonDict) -> JsonDict:
        result = self.jsonata_expr.evaluate(a_dict)

        return self.post_transform(result)

    def post_transform(self, a_dict: JsonDict) -> JsonDict:
        return a_dict

    @staticmethod
    def from_expression(expression_name: str) -> JsonataTransformer:
        with expression_file_path(expression_name) as expr_file_path:
            with open(expr_file_path, 'r') as fd:
                return JsonataTransformer(fd.read())
