# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Locations page: locations, officers (with the Public Information
Chair mirror) and fellowships."""

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import Location, db
from .core import _get_site_setting, bp

# --- Locations ---


def _location_address_payload():
    """Pull street/city/state/zip from the request form, sync the
    legacy `address` column from those parts so callers reading the
    single-string field stay correct, and return the dict that
    `Location` columns can be **-spread into."""
    street = (request.form.get("street") or "").strip() or None
    city = (request.form.get("city") or "").strip() or None
    state = (request.form.get("state") or "").strip() or None
    zipc = (request.form.get("zip_code") or "").strip() or None
    csz_parts = [p for p in [city, " ".join(p for p in [state, zipc] if p) or None] if p]
    csz_line = (
        ", ".join(p for p in [city, " ".join(p for p in [state, zipc] if p)] if p)
        if (city or state or zipc)
        else ""
    )
    address_lines = [p for p in [street, csz_line] if p]
    address = "\n".join(address_lines) if address_lines else None
    # Legacy single-line fallback — admins authoring with the old form
    # may still post `address` directly; honour it when none of the
    # split fields are filled in.
    if not address and (request.form.get("address") or "").strip():
        address = request.form.get("address").strip()
    return {"street": street, "city": city, "state": state, "zip_code": zipc, "address": address}


def _can_edit_locations():
    """Locations gate — admins always; frontend editors too once the
    capability is granted (admin-only today, semantically aligned
    with footer editing). Centralised so the listing route, the
    create/edit/delete handlers, and any future API all use the same
    rule."""
    return current_user.is_admin() or current_user.can_edit_frontend()


@bp.route("/locations")
@login_required
def locations():
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    from ..models import Fellowship, IntergroupOfficer

    items = Location.query.order_by(Location.name).all()
    # The Public Information Chair is on the officers list as its card says
    # (a no-op write when it already matches).
    _sync_pic_officer()
    db.session.commit()
    officers = IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id).all()
    fellowships = Fellowship.query.order_by(Fellowship.sort_order, Fellowship.id).all()
    pic = _pic_officer()
    return render_template(
        "locations.html",
        locations=items,
        officers=officers,
        fellowships=fellowships,
        pic_officer_id=pic.id if pic else None,
    )


# The officer that mirrors Settings → Global's Public Information Chair
# card: on the officers list under the card's title and with its name, phone
# and email, and not deleted from there, for as long as the card has any
# details. Marked is_pic; before that flag existed it was the row titled
# Public Information Chair, which is adopted the first time it's looked for.
# Not every fellowship has the position: with an empty card there is no such
# row, and one that was there is an officer like any other.
PIC_OFFICER_ROLE = "Public Information Chair"


def _has_chair(s):
    return bool(s and (s.pic_title or s.pic_name or s.pic_email or s.pic_phone))


def _release_pic_officer():
    """The card was emptied: its row is left vacant, to edit or remove."""
    from ..models import IntergroupOfficer

    for o in IntergroupOfficer.query.filter_by(is_pic=True):
        o.is_pic = False
        o.name = o.phone = o.email = None


def _pic_officer(create=False):
    from ..models import IntergroupOfficer

    if not _has_chair(_get_site_setting()):
        return None
    o = (
        IntergroupOfficer.query.filter_by(is_pic=True)
        .order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id)
        .first()
    )
    if o is None:
        s = _get_site_setting()
        titles = {PIC_OFFICER_ROLE.lower(), s.pic_role_label.lower()}
        o = next(
            (
                x
                for x in IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id)
                if (x.role or "").strip().lower() in titles
            ),
            None,
        )
        if o is not None:
            o.is_pic = True
    if o is None and create:
        o = IntergroupOfficer(role=PIC_OFFICER_ROLE, sort_order=0, is_pic=True)
        db.session.add(o)
    return o


def _sync_pic_officer():
    """Copy the Public Information Chair card onto its officer row,
    adding the row if it's missing. The caller commits."""
    s = _get_site_setting()
    if not _has_chair(s):
        return _release_pic_officer()
    o = _pic_officer(create=True)
    o.role = s.pic_role_label
    o.name = s.pic_name or None
    o.phone = s.pic_phone or None
    o.email = s.pic_email or None
    return o


@bp.route("/officers/save", methods=["POST"])
@login_required
def officers_save():
    """Save the repeatable Intergroup officers table from Settings →
    Global. Mirrors the form-array pattern used by /intergroupemail/edit:
    arrays of ids / roles / names / phones / emails, one slot per row.
    Empty rows are dropped. Existing rows whose ids aren't in the
    submission are deleted, so unchecking-by-removal works.
    """
    if not _can_edit_locations():
        flash("You don't have permission to manage Intergroup officers.", "danger")
        return redirect(url_for("main.index"))
    from ..models import IntergroupOfficer

    ids = request.form.getlist("officer_id")
    roles = request.form.getlist("officer_role")
    names = request.form.getlist("officer_name")
    phones = request.form.getlist("officer_phone")
    emails = request.form.getlist("officer_email")
    existing = {o.id: o for o in IntergroupOfficer.query.all()}
    pic = _pic_officer()
    seen = {pic.id} if pic else set()
    for pos, (oid, role, name, phone, email) in enumerate(zip(ids, roles, names, phones, emails)):
        role = (role or "").strip()
        name = (name or "").strip()
        phone = (phone or "").strip()
        email = (email or "").strip()
        # Drop rows where every cell is blank — they're empty placeholder
        # rows the admin opened with "+ Add officer" but never filled in.
        if not role and not name and not phone and not email:
            continue
        if pic and oid == str(pic.id):
            # Its details come from the Public Information Chair card;
            # only its place in the list is taken from here.
            pic.sort_order = pos
            continue
        if oid and oid.isdigit() and int(oid) in existing:
            o = existing[int(oid)]
            o.role = role
            o.name = name or None
            o.phone = phone or None
            o.email = email or None
            o.sort_order = pos
            seen.add(o.id)
        else:
            db.session.add(
                IntergroupOfficer(
                    role=role,
                    name=name or None,
                    phone=phone or None,
                    email=email or None,
                    sort_order=pos,
                )
            )
    for oid, o in existing.items():
        if oid not in seen:
            db.session.delete(o)
    _sync_pic_officer()
    db.session.commit()
    flash("Intergroup officers updated", "success")
    return redirect(
        url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {}))
    )


@bp.route("/fellowships/save", methods=["POST"])
@login_required
def fellowships_save():
    """Save the repeatable Fellowships Index table from Settings →
    Global. Same form-array reconciliation pattern as officers_save:
    parallel ``fellowship_*`` arrays, one slot per row. Empty rows
    (no name) are dropped. Existing rows whose ids aren't in the
    submission are deleted, so unchecking-by-row-removal works.

    Each row submits exactly one ``fellowship_is_virtual`` value
    ("0" or "1") via a hidden input that the per-row JS keeps in
    lockstep with the visible Virtual toggle. That contract is what
    keeps the parallel arrays aligned — a missing or doubled-up
    submission would shift every subsequent row's virtual flag, so
    the template must always render the hidden input alongside the
    checkbox. Virtual rows have their country + state_region wiped
    at save time so a future toggle back to regional starts clean.
    """
    if not _can_edit_locations():
        flash("You don't have permission to manage the Fellowships Index.", "danger")
        return redirect(url_for("main.index"))
    from ..models import Fellowship

    ids = request.form.getlist("fellowship_id")
    names = request.form.getlist("fellowship_name")
    countries = request.form.getlist("fellowship_country")
    regions = request.form.getlist("fellowship_state_region")
    urls = request.form.getlist("fellowship_url")
    raw_virtual = request.form.getlist("fellowship_is_virtual")
    virtuals = [v == "1" for v in raw_virtual]
    existing = {f.id: f for f in Fellowship.query.all()}
    seen = set()
    rows = list(zip(ids, names, virtuals, countries, regions, urls))
    for pos, (fid, name, is_virtual, country, region, url) in enumerate(rows):
        name = (name or "").strip()
        if not name:
            # Blank rows are placeholders the admin opened with
            # +Add but never filled in. Drop them silently.
            continue
        country = (country or "").strip()
        region = (region or "").strip()
        url = (url or "").strip()
        if is_virtual:
            country = ""
            region = ""
        if fid and fid.isdigit() and int(fid) in existing:
            f = existing[int(fid)]
            f.name = name
            f.is_virtual = bool(is_virtual)
            f.country = country or None
            f.state_region = region or None
            f.url = url or None
            f.sort_order = pos
            seen.add(f.id)
        else:
            db.session.add(
                Fellowship(
                    name=name,
                    is_virtual=bool(is_virtual),
                    country=country or None,
                    state_region=region or None,
                    url=url or None,
                    sort_order=pos,
                )
            )
    for fid, f in existing.items():
        if fid not in seen:
            db.session.delete(f)
    db.session.commit()
    flash("Fellowships Index updated", "success")
    return redirect(
        url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {}))
    )


@bp.route("/locations/new", methods=["POST"])
@login_required
def location_new():
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    name = request.form["name"].strip()
    ltype = request.form.get("location_type", "in_person")
    if ltype not in ("in_person", "online"):
        ltype = "in_person"
    payload = _location_address_payload()
    from ..safeurl import sanitize_url

    maps_url = sanitize_url(request.form.get("maps_url"))
    website_url = sanitize_url(request.form.get("website_url"))
    notes = request.form.get("notes", "").strip() or None
    if ltype == "online":
        payload = {"street": None, "city": None, "state": None, "zip_code": None, "address": None}
        maps_url = None
    if not name:
        flash("Name required", "danger")
    elif Location.query.filter_by(name=name).first():
        flash("Location already exists", "danger")
    else:
        db.session.add(
            Location(
                name=name,
                location_type=ltype,
                maps_url=maps_url,
                website_url=website_url,
                notes=notes,
                **payload,
            )
        )
        db.session.commit()
        flash("Location added", "success")
    return redirect(
        url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {}))
    )


@bp.route("/locations/<int:lid>/edit", methods=["POST"])
@login_required
def location_edit(lid):
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    loc = db.session.get(Location, lid) or abort(404)
    loc.name = request.form["name"].strip()
    ltype = request.form.get("location_type", "in_person")
    if ltype not in ("in_person", "online"):
        ltype = "in_person"
    loc.location_type = ltype
    # Notes + website URL apply to both in-person and online locations.
    from ..safeurl import sanitize_url

    loc.notes = request.form.get("notes", "").strip() or None
    loc.website_url = sanitize_url(request.form.get("website_url"))
    if ltype == "online":
        loc.street = loc.city = loc.state = loc.zip_code = None
        loc.address = None
        loc.maps_url = None
    else:
        payload = _location_address_payload()
        loc.street = payload["street"]
        loc.city = payload["city"]
        loc.state = payload["state"]
        loc.zip_code = payload["zip_code"]
        loc.address = payload["address"]
        loc.maps_url = sanitize_url(request.form.get("maps_url"))
    db.session.commit()
    flash("Location updated", "success")
    return redirect(
        url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {}))
    )


@bp.route("/locations/<int:lid>/delete", methods=["POST"])
@login_required
def location_delete(lid):
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    loc = db.session.get(Location, lid) or abort(404)
    db.session.delete(loc)
    db.session.commit()
    flash("Location deleted", "success")
    return redirect(
        url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {}))
    )
