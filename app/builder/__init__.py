"""The visual builder: elements, their controls, the CSS they compile to, and
the renderer that turns a document's tree of elements into HTML.

The same element templates and the same CSS rules run in two places: here,
for the public site (Jinja2 and builder/css.py), and in the builder's canvas
(Nunjucks and static/builder/js/compiler.js), so an edit shows at once.
tests/test_builder_parity.py keeps the two in step. docs/BUILDER.md
describes how an element is made.
"""

# What screens call it. The screen that explains the "(alpha)" is
# templates/frontend_builder_about.html, in the menu of both websites.
NAME = "page builder (alpha)"
TITLE = "Page builder (alpha)"
