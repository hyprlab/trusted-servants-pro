"""Content Reveal: Breakdance's Content Reveal, a container that shows its
children up to a height (or a number of lines) under a fading overlay,
with a button that reveals the rest (static/site/components/content_reveal.js)."""

_LOREM = (
    "<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Maecenas pulvinar ex ut dolor porttitor, ut "
    "ultricies leo porttitor. Etiam ac convallis nisl. Curabitur dapibus nec nunc nec iaculis. Quisque vitae "
    "ullamcorper risus. Ut rhoncus convallis nisi eget accumsan. Integer vitae lectus iaculis, volutpat diam "
    "eu, faucibus enim. Maecenas augue purus, hendrerit ac fermentum a, mollis ut nisl. Cras egestas lobortis "
    "dolor. Quisque nunc felis, bibendum quis risus ac, facilisis ultrices enim.</p><p>Maecenas mattis dolor "
    "est, in hendrerit libero ornare eget. Nam eget tortor et diam laoreet aliquam id ut dui. Interdum et "
    "malesuada fames ac ante ipsum primis in faucibus. Aenean convallis molestie massa, id luctus ex "
    "scelerisque scelerisque. Integer bibendum ullamcorper mi. Sed congue, nibh et tincidunt vulputate, turpis "
    "risus maximus mauris, eget commodo nulla risus eu ante. Nulla at dolor aliquam quam accumsan venenatis."
    "</p><p>Duis ullamcorper ornare metus at condimentum. Sed a nibh nec arcu tincidunt pretium. Vivamus "
    "fringilla, ex quis luctus semper, nunc velit accumsan nunc, nec viverra lacus orci sit amet lacus.</p>"
)

ELEMENT = {
    "type": "content_reveal",
    "v": 2,
    "label": "Content Reveal",
    "category": "advanced",
    "icon": "unfold-vertical",
    "container": True,
    "default_children": [{"type": "rich_text", "props": {"content": {"content": {"text": _LOREM}}}}],
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "hide_by": "height",
                        "max_height": "180px",
                        "scroll_to_top_when_closed": True,
                        "labels": {"reveal_label": "Show <all>", "hide_label": "Show less"},
                    }
                },
                "design": {
                    "content": {"transition": "400ms", "max_width": "720px"},
                    "overlay": {
                        "vertical_alignment": "flex-start",
                        "button": {"style": "text", "text": {"typography": {"color": "#06c"}}},
                        "gradient": "linear-gradient(0deg, #fff 0%, transparent 100%)",
                    },
                    "spacing": {
                        "container": {"margin_top": "10px", "margin_bottom": "10px"},
                        "before_button": {"@base": "20px", "@phone_portrait": "10px"},
                    },
                },
            },
            "children": [],
        },
        {
            "props": {
                "content": {"content": {"hide_by": "lines", "max_lines": 4, "max_height": "100px"}},
                "design": {"overlay": {"gradient": {"value": "linear-gradient(red, blue)"}}},
            },
            "children": [],
        },
    ],
}
