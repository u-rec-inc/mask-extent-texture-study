"""Explicit loader for provider implementations kept outside this package.

The public distribution intentionally contains only provider-neutral contracts.
Loading external code is opt-in through an environment variable whose value is
``module:function``. The referenced module must not be part of this repository.
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Callable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def load_external_factory(environment_variable: str) -> Callable:
    """Load an explicitly selected factory from outside the public source tree."""

    spec = os.environ.get(environment_variable, "").strip()
    if not spec:
        raise RuntimeError(
            f"{environment_variable} is not set; expected an external "
            "'module:function' provider"
        )
    module_name, separator, attribute = spec.partition(":")
    if not separator or not module_name or not attribute or ":" in attribute:
        raise RuntimeError(
            f"invalid {environment_variable}; expected exactly 'module:function'"
        )

    module = importlib.import_module(module_name)
    module_file = getattr(module, "__file__", None)
    if module_file is not None:
        resolved = Path(module_file).resolve()
        if resolved.is_relative_to(REPO_ROOT):
            raise RuntimeError(
                f"{environment_variable} must reference provider code outside "
                "this repository"
            )

    factory = getattr(module, attribute, None)
    if not callable(factory):
        raise RuntimeError(f"external provider factory is not callable: {spec}")
    return factory
