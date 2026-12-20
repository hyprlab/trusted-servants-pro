"""Team Member: a Hyprweb element with Breakdance's panel layout, a photo
beside or above a name, role, bio and social links (each network's icon is
in the template)."""

from . import _upgrade_c as U

ELEMENT = {
    "type": "team_member",
    "v": 2,
    "label": "Team Member",
    "category": "blocks",
    "icon": "square-user",
    "inline": {"key": "content.content.name", "mode": "plain", "selector": ".hw-team-member__name"},
    "fixtures": "FIXTURES",
}

_LINKS = [
    {"network": "email", "link": {"type": "email", "url": "priya@example.com"}},
    {
        "network": "github",
        "link": {"type": "url", "url": "https://github.com/p", "new_tab": True},
        "aria_label": "Code",
    },
    {
        "network": "custom",
        "icon": {"svg": '<path d="M20 6 9 17l-5-5"/>', "kind": "stroke"},
        "link": {"type": "url", "url": "/me"},
    },
    {"network": "nope"},
    {"network": "mastodon"},
]
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "photo": {"url": "/media/p.jpg", "alt": "", "width": 400, "height": 400},
                    "photo_options": {"alt": "Priya", "lazy_load": True},
                    "name": "Priya & Co",
                    "role": "Design",
                    "bio": "Line one\nLine <two>",
                    "name_tag": "h4",
                },
                "social": {"links": _LINKS},
            },
            "design": {
                "container": {
                    "alignment": {"@base": "left", "@phone_portrait": "center"},
                    "width": "480px",
                    "background": "#fafafa",
                    "padding": {"top": "20px", "left": "20px"},
                    "borders": {
                        "radius": {"all": "8px"},
                        "shadow": [{"x": 0, "y": 2, "blur": 6, "color": "#0002"}],
                    },
                },
                "photo": {
                    "position": "left",
                    "top_at": "phone_landscape",
                    "vertical_alignment": "middle",
                    "width": {"@base": "120px", "@phone_portrait": "90px"},
                    "height": "120px",
                    "aspect_ratio": "1",
                    "object_fit": "cover",
                    "object_position": {"x": 40, "y": 20},
                    "borders": {
                        "radius": {"all": "50%"},
                        "border": {"all": {"width": "2px", "color": "#fff"}},
                    },
                    "filter": {
                        "filters": [{"type": "grayscale", "amount": "100%"}],
                        "filters_hover": [{"type": "grayscale", "amount": "0%"}],
                    },
                },
                "typography": {
                    "name": {"color": "#111", "typography": {"size": "22px"}},
                    "role": {"color": {"@base": "#09f", "@tablet_portrait": "#06c"}},
                    "bio": {"typography": {"size": "15px"}},
                },
                "social_icons": {
                    "icon_color": "#666",
                    "icon_color_hover": "#000",
                    "background": "#eee",
                    "background_hover": "#ddd",
                    "size": {"@base": "18px", "@phone_portrait": "16px"},
                    "padding": "8px",
                    "shape": "custom",
                    "radius": "4px",
                    "space_between": "10px",
                    "transition_duration": "200ms",
                },
                "spacing": {
                    "after_photo": "24px",
                    "below_name": "4px",
                    "below_role": {"@base": "8px"},
                    "above_social": "12px",
                    "container": {"margin_top": "10px", "margin_bottom": "20px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {"name": "Sam"},
                "social": {"links": [{"network": "x", "link": {"type": "url", "url": "/x"}}]},
            },
            "design": {
                "photo": {"position": "right", "vertical_alignment": "bottom"},
                "social_icons": {"shape": "100%"},
                "container": {"alignment": "right"},
            },
        }
    },
]

# What version 1 rendered when a prop was left alone.
_V1 = {
    "name": "Priya Raman",
    "role": "Head of design",
    "bio": "Priya leads the design team and looks after how every page reads and feels.",
    "socials": [
        {"network": "linkedin", "url": "https://www.linkedin.com/"},
        {"network": "x", "url": "https://x.com/"},
    ],
    "new_tab": True,
    "layout": "stacked",
    "align": "center",
    "photo_size": "160px",
    "photo_ratio": "1",
    "photo_radius": {"tl": "50%", "tr": "50%", "br": "50%", "bl": "50%"},
    "part_gap": "16px",
    "text_gap": "6px",
    "social_size": "18px",
    "social_gap": "12px",
    "social_color": "var(--hw-color-muted)",
    "social_color:hover": "var(--hw-color-primary)",
    "name_typography": {
        "size": "20px",
        "weight": "700",
        "line_height": "1.3",
        "color": "var(--hw-color-heading)",
    },
    "role_typography": {"size": "14px", "weight": "600", "color": "var(--hw-color-primary)"},
    "bio_typography": {"size": "15px", "color": "var(--hw-color-muted)"},
}
NETWORKS = {
    "facebook",
    "x",
    "instagram",
    "linkedin",
    "youtube",
    "tiktok",
    "github",
    "mastodon",
    "bluesky",
    "threads",
    "discord",
    "pinterest",
    "whatsapp",
    "telegram",
    "dribbble",
    "behance",
    "vimeo",
    "email",
    "rss",
    "custom",
}


def _link(item: dict, new_tab) -> dict | None:
    url = str(item.get("url") or "").strip()
    if not url:
        return None
    if item.get("network") == "email":
        return {"type": "email", "url": url[7:] if url.startswith("mailto:") else url}
    out = {"type": "url", "url": url}
    if new_tab:
        out["new_tab"] = True
    return out


def UPGRADE(p: dict) -> dict:
    """Team members saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    p.pop("networks", None)
    o = U.Out()
    c = "content.content."
    photo = p.pop("photo", None)
    if isinstance(photo, dict) and photo.get("url"):
        o.put(c + "photo", photo)
    o.put(c + "name", p.pop("name", None))
    o.put(c + "role", p.pop("role", None))
    o.put(c + "bio", p.pop("bio", None))
    o.put(c + "name_tag", "h3")
    new_tab = p.pop("new_tab", None)
    links = []
    for item in p.pop("socials", None) or []:
        if not isinstance(item, dict):
            continue
        lnk = _link(item, new_tab)
        if lnk is None:
            continue
        net = item.get("network") or "custom"
        links.append({"network": net if net in NETWORKS else "custom", "link": lnk})
    o.put("content.social.links", links)
    side = p.pop("layout", None) == "side"
    o.put("design.photo.position", "left" if side else "top")
    if side:
        o.put("design.photo.top_at", "phone_landscape")
    o.put("design.container.alignment", p.pop("align", None))
    o.put("design.photo.width", p.pop("photo_size", None))
    o.put("design.photo.aspect_ratio", p.pop("photo_ratio", None))
    o.put("design.photo.object_fit", "cover")
    o.put("design.photo.borders.radius", p.pop("photo_radius", None))
    if p.pop("photo_grayscale", None):
        o.put("design.photo.filter.filters", [{"type": "grayscale", "amount": "100%"}])
        o.put("design.photo.filter.filters_hover", [{"type": "grayscale", "amount": "0%"}])
    o.put("design.spacing.after_photo", p.pop("part_gap", None))
    gap = p.pop("text_gap", None)
    for k in ("below_name", "below_role", "above_social"):
        o.put("design.spacing." + k, gap)
    o.put("design.social_icons.size", p.pop("social_size", None))
    o.put("design.social_icons.space_between", p.pop("social_gap", None))
    o.put("design.social_icons.icon_color", p.pop("social_color", None))
    o.put("design.social_icons.icon_color_hover", p.pop("social_color:hover", None))
    o.typo("design.typography.name", p.pop("name_typography", None))
    o.typo("design.typography.role", p.pop("role_typography", None))
    o.typo("design.typography.bio", p.pop("bio_typography", None))
    return o.finish(p)
