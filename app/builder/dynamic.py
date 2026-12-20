# SPDX-License-Identifier: AGPL-3.0-or-later
"""Dynamic data, as far as TS Pro has it.

Hyprweb lets a prop hold ``{"$dyn": "post.title", ...}`` and fills it from
the post or entry a template shows. TS Pro's pages show no such record, so
its builder offers no dynamic fields (``catalog`` is empty) and a dynamic
value that arrives anyway (pasted from Hyprweb) renders as its fallback.
"""

from __future__ import annotations


class Context:
    """What dynamic values would read; TS Pro pages have nothing to offer."""

    kind = None
    main = None


def is_dyn(v) -> bool:
    return isinstance(v, dict) and "$dyn" in v


def _empty(v, ctype: str):
    fallback = v.get("fallback") if isinstance(v, dict) else None
    if ctype in ("image", "image_url", "media"):
        return v.get("fallback_image") or {}
    if ctype == "video":
        return v.get("fallback_video") or ""
    return fallback if isinstance(fallback, str) else ""


def resolve_props(props: dict, control_types: dict, ctx=None) -> dict:
    out = {}
    for key, v in props.items():
        ctype = control_types.get(key.split(":")[0], "text")
        out[key] = _empty(v, ctype) if is_dyn(v) else v
    return out


def resolve_tree(props, types: dict, ctx=None, prefix: str = ""):
    if is_dyn(props):
        base = prefix[:-6] if prefix.endswith("_hover") else prefix
        return _empty(props, types.get(prefix) or types.get(base) or "text")
    if isinstance(props, dict):
        if any(isinstance(k, str) and k.startswith("@") for k in props):
            return {k: resolve_tree(v, types, ctx, prefix) for k, v in props.items()}
        return {
            k: resolve_tree(v, types, ctx, f"{prefix}.{k}" if prefix else str(k)) for k, v in props.items()
        }
    if isinstance(props, list):
        if types.get(prefix) == "repeater":
            return [resolve_tree(item, types, ctx, prefix + "[]") for item in props]
        return [resolve_tree(item, types, ctx, prefix) for item in props]
    return props


def catalog() -> list:
    return []
