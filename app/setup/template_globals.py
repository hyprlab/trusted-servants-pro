# SPDX-License-Identifier: AGPL-3.0-or-later
"""Jinja globals: the helpers, catalogs and settings templates call, from
icons and dynamic backgrounds to fonts, design tokens, the sidebar and role
tiers. Registered in a fixed order."""

from .. import help_contact
from .filters import _css_color, _css_length
from .template_data import (
    _all_blog_categories,
    _all_blog_tags,
    _all_libraries,
    _backup_targets_for_template,
    _blog_block_data,
    _image_shape,
    _intergroup_officer,
    _intergroup_officers,
    _is_offsite,
    _library_block_data,
    _lookup_locations_by_ids,
    _now_year,
    _slug_history_rows,
)


def register_template_globals(app):
    _admin_helpers(app)
    _render_helpers(app)
    _dynbg_catalog(app)
    _dynbg_options(app)
    _colors_and_version(app)
    _content_helpers(app)
    _site_parts(app)
    _fonts_and_blocks(app)
    _css_and_design(app)
    _sidebar_and_roles(app)


def _admin_helpers(app):
    app.jinja_env.globals["backup_targets"] = _backup_targets_for_template
    from ..metrics import prime as _prime_metrics

    _prime_metrics()

    from ..icons import icon as _icon

    app.jinja_env.globals["icon"] = _icon
    from ..event_dates import event_when as _event_when

    app.jinja_env.globals["event_when"] = _event_when
    app.jinja_env.globals["is_offsite"] = _is_offsite
    from ..fe_admin_nav import fe_subnav as _fe_subnav

    app.jinja_env.globals["fe_subnav"] = _fe_subnav
    from .. import builder as _builder
    from ..updates import SOURCE_URL as _SOURCE_URL

    app.jinja_env.globals.update(
        builder_name=_builder.NAME,
        builder_title=_builder.TITLE,
        builder_issues_url=f"{_SOURCE_URL}/issues",
    )


def _render_helpers(app):
    from ..responsive import register as _register_responsive

    _register_responsive(app)
    # Pages and popups render from the builder's tree (app/builder).
    from ..builder.ts_render import register as _register_builder

    _register_builder(app)
    from ..widths import width_px as _width_px

    app.jinja_env.globals["width_px"] = _width_px
    from ..chance import seed as _page_seed
    from ..utility_bar import live_turn as _live_turn

    app.jinja_env.globals["live_turn"] = _live_turn
    app.jinja_env.globals["page_seed"] = _page_seed
    from ..page_look import bg_image_url as _page_bg_url
    from ..page_look import particle_inks as _particle_inks

    app.jinja_env.globals["page_bg_url"] = _page_bg_url
    app.jinja_env.globals["page_particle_inks"] = _particle_inks
    from ..form_specs import field_map as _field_map
    from ..form_specs import resolve_fields as _resolve_fields

    app.jinja_env.globals["builtin_form_fields"] = _resolve_fields
    app.jinja_env.globals["builtin_field_map"] = _field_map

    # Click-to-reveal shortening for long IPv6 values in the Watchtower
    # tables — see app/ipfmt.py. A global rather than a filter because
    # it returns a dict the template destructures, not a rendered value.
    from ..ipfmt import ip_display as _ip_display

    app.jinja_env.globals["ip_display"] = _ip_display

    # The dashboard's What's new widget reads RELEASE_NOTES.md at render
    # time, so editing that file is the only step needed to update it.
    from .. import release_notes as _release_notes
    from .. import updates as _updates

    app.jinja_env.globals["app_release_notes"] = _release_notes.load_release_notes
    # SOURCE_URL, RELEASES_URL, ISSUES_URL and RELEASE_NOTES_URL on GitHub.
    app.jinja_env.globals["app_links"] = _updates


def _dynbg_catalog(app):
    # Dynamic-background catalog. The admin's dynbg picker macro and
    # any future template that wants to enumerate available presets
    # reads this at render time, so a new entry in app/dynbg/catalog.py
    # appears in every picker the moment it's added.
    from .. import dynbg as _dynbg

    app.jinja_env.globals["dynbg_catalog"] = lambda: _dynbg.CATALOG
    app.jinja_env.globals["dynbg_overlays"] = lambda: _dynbg.OVERLAYS
    # Helpers used by the trigger macro + public render partials so
    # template authors don't have to import Python to decode a stored
    # config blob into its (overlay, colors, scope, grain knobs)
    # shape, generate the noise-grain data-URL with admin-chosen
    # size/intensity, or resolve the per-render colour palette
    # (which differs from the saved palette when `randomize` is on).
    app.jinja_env.globals["dynbg_decode"] = _dynbg.decode_config
    # Effective render key: hands back the `-classic` twin for a config
    # written before the light/dark rework, so existing surfaces keep
    # the recipe they were designed against until an admin re-picks.
    # Feed it the RAW config (a decoded one always has a filled `modes`
    # block and would read as already-migrated).
    app.jinja_env.globals["dynbg_render_key"] = _dynbg.render_key
    app.jinja_env.globals["dynbg_colors_css"] = _dynbg.colors_to_css_vars
    app.jinja_env.globals["dynbg_resolve_colors"] = _dynbg.resolve_colors
    app.jinja_env.globals["dynbg_resolve_positions"] = _dynbg.resolve_positions_css
    from .. import login_bg as _login_bg

    app.jinja_env.globals["login_bg"] = _login_bg.resolve
    app.jinja_env.globals["login_transition"] = _login_bg.transition
    app.jinja_env.globals["LOGIN_FLIGHTS"] = _login_bg.FLIGHTS


def _dynbg_options(app):
    from .. import dynbg as _dynbg

    # Storage-shape (non-default only) re-encode of a decoded `modes`
    # block — the picker trigger stamps this as its JSON blob so a
    # legacy single-mode config round-trips in the per-mode shape.
    app.jinja_env.globals["dynbg_encode_modes"] = lambda modes: _dynbg.normalize_modes(
        modes, fill_defaults=False
    )
    # Per-mode default for one tone slider — the picker's trigger chip
    # uses it to decide whether a value is worth printing in the summary
    # line (`rnd_light` is the one key whose default differs per mode).
    app.jinja_env.globals["dynbg_tone_default"] = _dynbg.tone_default
    app.jinja_env.globals["dynbg_noise_url"] = _dynbg.noise_grain_data_url
    # Per-render randomised inline-style for a preset thumbnail (fresh
    # palette + positions each load) — drives the picker grid thumbs.
    app.jinja_env.globals["dynbg_thumb_style"] = _dynbg.thumb_style
    # Per-preset knob CSS-vars (dot size/gap, line angle/thickness, …)
    # stamped on a surface's dynbg-host so the recipe reads them.
    app.jinja_env.globals["dynbg_knobs_css"] = _dynbg.knobs_to_css_vars
    # Pattern-tile: the chosen motif as inline SVG, built per render, so
    # "random" spawns a different motif on every page load.
    app.jinja_env.globals["dynbg_pattern_svg"] = _dynbg.pattern_svg
    # Per-preset capability spec (which Options controls + knobs apply
    # to each background) — the modal stamps this as JSON to drive
    # show/hide + slider rendering. Also the overlay Size/Intensity
    # spec keyed by overlay so the modal can set per-overlay bounds.
    app.jinja_env.globals["dynbg_preset_caps"] = lambda: _dynbg.PRESET_CAPS
    app.jinja_env.globals["dynbg_overlay_knobs"] = lambda: _dynbg.OVERLAY_KNOBS
    # Per-template settings dict — list-page shells read this so the
    # admin's customize-panel choices (font / size / dynbg) take
    # effect on the public site. Falls back to flat columns inside
    # each shell when the per-template entry is empty.
    from ..frontend import template_settings as _template_settings

    app.jinja_env.globals["template_settings"] = _template_settings
    from ..frontend import template_type_vars as _template_type_vars

    app.jinja_env.globals["template_type_vars"] = _template_type_vars
    app.jinja_env.globals["dynbg_animated_keys"] = lambda: list(_dynbg.ANIMATED_KEYS)
    app.jinja_env.globals["dynbg_defaults"] = lambda: {
        "noise_size": _dynbg.NOISE_SIZE_DEFAULT,
        "noise_size_min": _dynbg.NOISE_SIZE_MIN,
        "noise_size_max": _dynbg.NOISE_SIZE_MAX,
        "noise_intensity": _dynbg.NOISE_INTENSITY_DEFAULT,
        "noise_intensity_min": _dynbg.NOISE_INTENSITY_MIN,
        "noise_intensity_max": _dynbg.NOISE_INTENSITY_MAX,
    }


def _colors_and_version(app):
    from ..colors import (
        avg_lightness as _avg_lightness,
    )
    from ..colors import (
        dark_variant as _dark_variant,
    )
    from ..colors import (
        hex_lightness as _hex_lightness,
    )
    from ..colors import (
        slugify as _slugify,
    )

    app.jinja_env.filters["dark_variant"] = _dark_variant
    app.jinja_env.filters["hex_lightness"] = _hex_lightness
    app.jinja_env.filters["avg_lightness"] = _avg_lightness
    app.jinja_env.filters["slugify"] = _slugify

    from ..version import __build_id__ as _app_build_id
    from ..version import __version__ as _app_version

    app.jinja_env.globals["app_version"] = _app_version
    app.jinja_env.globals["app_build_id"] = _app_build_id


def _content_helpers(app):
    app.jinja_env.globals["slug_history_rows"] = _slug_history_rows
    # Make THEMES available to every template so the global theme picker
    # in the website admin top bar always has its option list without
    # threading it through every render_template call.
    from ..frontend import THEMES as _THEMES

    app.jinja_env.globals["frontend_themes"] = _THEMES
    from .. import site_kind, websites

    app.jinja_env.globals["websites"] = websites.every
    app.jinja_env.globals["website_screens"] = websites.screens
    app.jinja_env.globals["website_spares"] = websites.spared
    app.jinja_env.globals["website_label"] = site_kind.label
    app.jinja_env.globals["website_face"] = site_kind.face
    app.jinja_env.globals["website_live"] = site_kind.is_live
    app.jinja_env.globals["website_overview"] = site_kind.overview_endpoint
    from ..routes.search_website import website_find

    app.jinja_env.globals["website_find"] = website_find

    # Canonical post URL — picks /archive/<slug> for archived posts and
    # the live /event/<slug> or /announcement/<slug> URL otherwise. Cards
    # and other list templates call this so a single archive flip on a
    # post propagates to every link without each partial re-deriving the
    # URL itself.
    from ..frontend import _post_url as _post_url_helper

    app.jinja_env.globals["post_url"] = _post_url_helper
    app.jinja_env.globals["image_shape"] = _image_shape
    # IANA timezone names + a "now in tz" helper for the Settings → Timezone
    # tab. Cached at module level — the zone list never changes at runtime.
    from ..timezone import available_timezone_names as _tz_names
    from ..timezone import now_in_name as _now_in_name

    app.jinja_env.globals["available_timezone_names"] = _tz_names
    app.jinja_env.globals["now_in_timezone"] = _now_in_name


def _site_parts(app):
    from .. import websites

    app.jinja_env.globals["utility_bar_admin"] = lambda site: websites.of(site).utility_bar(site)
    app.jinja_env.globals["utility_bar_icon_choices"] = lambda: [
        ("", "No icon"),
        ("phone", "Phone"),
        ("mail", "Mail"),
        ("info", "Info"),
        ("alert-triangle", "Warning"),
        ("bell", "Bell"),
        ("megaphone", "Megaphone"),
        ("calendar", "Calendar"),
        ("clock", "Clock"),
        ("camera", "Camera"),
        ("video", "Video"),
        ("users", "Users"),
        ("user", "User"),
        ("heart", "Heart"),
        ("star", "Star"),
        ("zap", "Zap"),
        ("help-circle", "Help"),
        ("globe", "Globe"),
        ("map-pin", "Map pin"),
        ("facebook", "Facebook"),
        ("instagram", "Instagram"),
        ("twitter", "Twitter"),
        ("youtube", "YouTube"),
        ("github", "GitHub"),
    ]

    # `footer_content(site)` resolves the structured footer content
    # (brand / columns / social / secondary nav / copyright) for any
    # template that includes a footer partial. Exposed as a global so
    # we don't have to thread it through every render_template call.
    from ..blocks import footer_content as _footer_content

    app.jinja_env.globals["footer_content"] = _footer_content
    app.jinja_env.globals["lookup_locations_by_ids"] = _lookup_locations_by_ids
    app.jinja_env.globals["now_year"] = _now_year


def _fonts_and_blocks(app):
    # Font helpers — resolve_fonts/font_css_vars are used by the public
    # base template to set semantic --fe-font-* CSS variables per theme.
    # frontend_fonts is now a callable that merges vendored fonts with
    # admin-uploaded CustomFont rows, so pickers reflect new uploads.
    from ..fonts import (
        ROLES as _FONT_ROLES,
    )
    from ..fonts import (
        all_fonts as _all_fonts,
    )
    from ..fonts import (
        custom_fonts as _custom_fonts,
    )
    from ..fonts import (
        font_css_vars as _font_css_vars,
    )
    from ..fonts import (
        font_stack as _font_stack,
    )

    app.jinja_env.globals["font_css_vars"] = _font_css_vars
    app.jinja_env.globals["frontend_fonts"] = _all_fonts
    app.jinja_env.globals["custom_fonts"] = _custom_fonts
    app.jinja_env.globals["font_stack"] = _font_stack
    from ..zoom_tech_doc import design_css as _zt_design_css
    from ..zoom_tech_doc import design_fonts as _zt_design_fonts

    app.jinja_env.globals["zt_design_css"] = _zt_design_css
    app.jinja_env.globals["zt_design_fonts"] = _zt_design_fonts
    app.jinja_env.globals["frontend_font_roles"] = _FONT_ROLES
    app.jinja_env.globals["intergroup_officers"] = _intergroup_officers
    app.jinja_env.globals["help_contact"] = help_contact
    app.jinja_env.globals["intergroup_officer"] = _intergroup_officer
    app.jinja_env.globals["library_block_data"] = _library_block_data
    app.jinja_env.globals["all_libraries"] = _all_libraries
    app.jinja_env.globals["blog_block_data"] = _blog_block_data
    app.jinja_env.globals["all_blog_categories"] = _all_blog_categories
    app.jinja_env.globals["all_blog_tags"] = _all_blog_tags


def _css_and_design(app):
    app.jinja_env.filters["css_color"] = _css_color
    app.jinja_env.filters["css_length"] = _css_length
    # Site-wide design tokens. Same layered model as fonts: theme
    # defaults + per-site overrides → flat dict + a CSS-vars string the
    # public base template inlines on <body>.
    from ..design import (
        DESIGN_FIELDS as _DESIGN_FIELDS,
    )
    from ..design import (
        DESIGN_FIELDS_BY_KEY as _DESIGN_FIELDS_BY_KEY,
    )
    from ..design import (
        derive_dark_color as _derive_dark_color,
    )
    from ..design import (
        design_css_vars as _design_css_vars,
    )
    from ..design import (
        neobrutal_hero_css_vars as _neobrutal_hero_css_vars,
    )
    from ..design import (
        resolve_design as _resolve_design,
    )

    app.jinja_env.globals["design_css_vars"] = _design_css_vars
    app.jinja_env.globals["neobrutal_hero_css_vars"] = _neobrutal_hero_css_vars
    app.jinja_env.globals["resolve_design"] = _resolve_design
    app.jinja_env.globals["derive_dark_color"] = _derive_dark_color
    app.jinja_env.globals["design_fields"] = _DESIGN_FIELDS
    app.jinja_env.globals["design_fields_by_key"] = _DESIGN_FIELDS_BY_KEY


def _sidebar_and_roles(app):
    # Sidebar data layer — single source of truth for what shows up in
    # the main sidebar, with sorting + manual ordering applied.
    from flask import request as _req
    from flask import url_for as _url_for
    from flask_login import current_user as _cu

    from ..sidebar import admin_reorder_catalog as _sidebar_catalog
    from ..sidebar import build_sidebar as _build_sidebar

    def _sidebar_for_template(site, nav_links):
        return _build_sidebar(site, _cu, _req.endpoint, nav_links, _url_for)

    app.jinja_env.globals["sidebar_data"] = _sidebar_for_template
    app.jinja_env.globals["sidebar_reorder_catalog"] = _sidebar_catalog

    # Per-module role gating tiers.
    from ..permissions import ROLE_TIERS as _ROLE_TIERS
    from ..permissions import user_meets_role as _user_meets_role

    app.jinja_env.globals["role_tiers"] = _ROLE_TIERS
    app.jinja_env.globals["user_meets_role"] = _user_meets_role
