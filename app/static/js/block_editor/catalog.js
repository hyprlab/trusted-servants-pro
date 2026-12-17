// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the block types the palette offers, a new block's
   defaults (blankBlock) and the icon catalog cache. The first of the
   block_editor/ scripts: it starts the BlockEditorParts namespace the
   others add to (see mount.js). app/mcp/editor.py reads BLOCK_TYPES,
   TYPO_DEFAULTS and blankBlock from this file. */
(function () {
  const uid = () => Math.random().toString(36).slice(2, 10);

  const BLOCK_TYPES = [
    { type: 'paragraph',   label: 'Text', icon: '¶' },
    { type: 'heading',     label: 'Heading', icon: 'H' },
    { type: 'image',       label: 'Image', icon: '🖼' },
    { type: 'button',      label: 'Button', icon: '⏵' },
    { type: 'container',   label: 'Container', icon: '▦' },
    { type: 'video',       label: 'Video', icon: '▶' },
    { type: 'lottie',      label: 'Lottie', icon: '✦' },
    { type: 'intergroup_member', label: 'Officer', icon: '☻' },
    { type: 'intergroup_member_roster', label: 'Officer Roster', icon: '⚏' },
    { type: 'library',     label: 'Library', icon: '📚' },
    { type: 'blog_list',   label: 'Blog list', icon: '📰' },
    { type: 'code',        label: 'Code', icon: '</>' },
    { type: 'callout',     label: 'Callout', icon: '⚠' },
    { type: 'list',        label: 'List', icon: '•' },
    { type: 'separator',   label: 'Divider', icon: '—' },
    { type: 'toc_sidebar', label: 'Wiki sidebar', icon: '☰' },
    { type: 'icon',        label: 'Icon', icon: '★' },
    // Homepage section blocks — usable on any content page via the
    // same builder. `hero` embeds the site-wide hero (no per-block
    // config); `meetings` + `events` carry their own filter / display
    // settings, hydrated server-side per instance.
    { type: 'hero',        label: 'Hero', icon: '✦' },
    { type: 'meetings',    label: 'Meetings', icon: '🗓' },
    { type: 'events',      label: 'Events', icon: '📅' },
    { type: 'features',    label: 'Features', icon: '▦' },
    { type: 'faq',         label: 'FAQ', icon: '?' },
  ];

  // Default typography knobs every text-bearing block carries. Blank
  // values mean "inherit from theme / page" — the renderer only emits
  // an inline style when a value is non-empty, so unedited blocks
  // stay lightweight in HTML.
  const TYPO_DEFAULTS = {
    font_family: '',     // CSS font-family stack, blank = inherit
    font_size: '',       // CSS font-size (e.g. "1.125rem", "20px")
    font_weight: '',     // 400 | 500 | 600 | 700 | blank
    color: '',           // hex / blank
    align: '',           // left | center | right | blank
    line_height: '',     // CSS line-height value
  };

  function blankBlock(type) {
    const d = {
      paragraph: { md: '', ...TYPO_DEFAULTS },
      heading: { level: 3, text: '', ...TYPO_DEFAULTS },
      image: { src: '', alt: '', caption: '',
               width: '', max_width_pct: 100, align: '',
               caption_color: '', caption_size: '',
               // border_radius: 0-50 px (0 = sharp corners). shadow:
               // a preset key consumed by `_blocks.html` ('' = none,
               // 'sm' | 'md' | 'lg' | 'xl' for the four presets).
               border_radius: 0, shadow: '' },
      video: { src: '', poster: '' },
      // Lottie animation block. `src` is a JSON URL (uploaded file at
      // /pub/<filename>, or external CDN). `loop` / `autoplay` toggle
      // the lottie-web player options; `speed` is a 0.25..3 multiplier;
      // `max_width_pct` + `align` mirror the image block. `renderer`
      // chooses lottie-web's render mode (svg = sharp at any size,
      // canvas = better perf for very heavy animations).
      lottie: {
        src: '',
        loop: true,
        autoplay: true,
        speed: 1,
        width: '',
        max_width_pct: 100,
        align: 'center',
        bg_color: '',
        renderer: 'svg',
        // 'auto' = respect autoplay/loop directly. 'hover' = park at
        // frame 0, play forward on mouseenter, reverse back on
        // mouseleave (autoplay is implicitly false in hover mode).
        playback: 'auto',
      },
      // Intergroup member block — references one row from the
      // IntergroupOfficer table. The public renderer looks up the row
      // at request time so changes to officer info propagate without
      // re-saving every page that uses the block.
      intergroup_member: {
        officer_id: 0,
        show_role: true,
        show_name: true,
        show_phone: true,
        show_email: true,
      },
      // Officer roster — loops every IntergroupOfficer row into a card
      // grid. `columns` is 2 or 3; `gap` is any CSS length.
      intergroup_member_roster: {
        columns: 3,
        gap: '1rem',
        show_role: true,
        show_name: true,
        show_phone: true,
        show_email: true,
      },
      // Blog list — pulls a filtered list of BlogPost rows. Pick a
      // single category OR tag (or neither) to scope the block — that's
      // how a fellowship hosts multiple distinct frontend "blogs" out
      // of a single Posts table. ``style`` picks the visual treatment;
      // ``max_items`` caps the rendered list (0 = unlimited). Drafts
      // and archives are filtered server-side.
      blog_list: {
        category_id: 0,
        tag_id: 0,
        title: '',
        subtitle: '',
        style: 'cards',          // cards | list | headlines
        columns: 3,              // cards-only: 1..4
        gap: '1.25rem',
        max_items: 6,
        sort: 'newest',          // newest | oldest | title | random
        only_featured: false,
        only_pinned: false,
        show_image: true,
        show_summary: true,
        show_categories: true,
        show_date: true,
        show_more_link: true,
      },
      // Library — picks a Library row by id, renders its items.
      // `mode='all'` shows everything; `mode='granular'` shows only
      // the items whose ids are in `item_ids`. Style controls the
      // visual treatment.
      library: {
        library_id: 0,
        mode: 'all',
        item_ids: [],
        style: 'cards',
        columns: 2,
        gap: '1rem',
        show_description: true,
        show_thumbnails: true,
        show_categories: true,
        title: '',
        // Sort applied at render time. Default 'manual' preserves the
        // library's own position-based order so existing blocks keep
        // their look until an admin opts into a different sort.
        sort: 'manual',
        // Optional progressive disclosure: 0 = show every item; >0
        // shows the first N and renders a Load More button that
        // reveals the next batch on click.
        max_items: 0,
      },
      code: { lang: '', code: '' },
      callout: { variant: 'info', title: '', md: '' },
      list: { ordered: false, items: [''],
              bullet_style: '',  // disc | circle | square | decimal | blank
              display_style: '', // '' | 'cards' | 'checklist' | 'arrows' | 'pills'
              // Card-style overrides (only applied when display_style='cards')
              card_bg: '', card_bg_dark: '', card_bg_dark_mode: 'same',
              card_border_color: '', card_border_color_dark: '',
              card_border_color_dark_mode: 'same',
              card_border_radius: '',
              card_padding: '',
              card_gap: '',
              card_shadow: '',
              card_hover_lift: true,
              card_num_bg: '', card_num_bg_dark: '', card_num_bg_dark_mode: 'same',
              card_num_color: '', card_num_color_dark: '', card_num_color_dark_mode: 'same',
              ...TYPO_DEFAULTS },
      separator: {},
      button: {
        label: 'Click here',
        url: '',
        align: 'left',
        style: 'primary',     // primary | secondary | custom
        new_tab: false,
        // Custom-style colour overrides (hex). Blank values fall back
        // to the .fe-btn token recipe so a half-configured custom
        // button still renders sensibly.
        bg: '',
        hover_bg: '',
        text_color: '',
        hover_text: '',
        border: '',
        hover_border: '',
        shadow: '',
      },
      // Wiki sidebar — sticky on-page TOC built at render time from
      // the page's heading blocks. The block itself just carries
      // presentation knobs (title, max heading level to include,
      // whether it sticks to the viewport top).
      toc_sidebar: {
        title: 'On this page',
        max_level: 3,
        sticky: true,
        sticky_offset: 96,
      },
      // Icon block — single Lucide / custom icon. `name` is an icon
      // ref accepted by `icon()` server-side; `size` is rendered as
      // `font-size` on the wrapper since `.icon` is sized via 1em.
      // Dark-mode colour rides the standard color/_dark/_dark_mode
      // triplet so the same picker drives both modes.
      icon: {
        name: '',
        size: 32,
        color: '',
        color_dark: '',
        color_dark_mode: 'same',
        align: 'center',
        url: '',
        new_tab: false,
      },
      // Nested-container block. Holds a `blocks` array of child blocks
      // (recursively editable) plus a tonne of layout / visual / hover
      // controls. Defaults are deliberately UNSTYLED — a freshly-
      // dropped container behaves like a plain `<div>` until the
      // admin styles it. Layout primitives (display, direction, etc.)
      // keep their CSS-default values; padding / gap / max-width are
      // zeroed so containers don't impose visible chrome by default.
      container: {
        // Admin-only friendly label surfaced in the structure tree —
        // public render ignores it. Empty = use the default
        // "Container" / "N-column row" wording.
        label: '',
        // ── Layout ──────────────────────────────────────────────────
        display: 'flex',           // flex | grid
        direction: 'column',        // row | column | row-reverse | column-reverse
        // Per-viewport flex direction override. Blank = "use the
        // default mobile collapse to column" (existing behaviour).
        // Otherwise: row | column | row-reverse | column-reverse —
        // wins at <=720px so admins can keep a row, reverse its
        // order, or surface the bottom child first on phones.
        mobile_direction: '',
        justify: 'flex-start',      // justify-content
        align: 'stretch',           // align-items
        wrap: false,                // flex-wrap
        grid_columns: 'repeat(2, 1fr)',
        gap: '0',
        // ── Spacing + width ────────────────────────────────────────
        padding: '0',
        // Per-viewport padding override. Blank = "use the desktop
        // padding on mobile too". Accepts any CSS padding shorthand
        // (single value, `top bottom`, `top right bottom left`, etc.).
        padding_mobile: '',
        // Free-form CSS height + min-height. Both blank = auto-sizing.
        // `height` is for the common "fill parent" case (e.g. `100%`
        // inside a grid cell so `justify-content: space-between`
        // actually has room to distribute children); `min_height` is
        // for the "at least N tall, but can grow" use case.
        height: '',
        min_height: '',
        width_mode: 'full',         // boxed | full — full = no max-width
        max_width: 0,
        // ── Background + border ────────────────────────────────────
        bg_color: '',               // empty → transparent
        border_width: 0,
        // Per-side width overrides. Empty string = "inherit
        // `border_width`" so the uniform value drives every side that
        // hasn't been customised. Setting any of these to an explicit
        // integer (incl. 0) overrides that side only — the renderer
        // switches from `border: <w>px ...` shorthand to the 4-value
        // `border-width: T R B L` shorthand when the four sides
        // differ.
        border_w_top: '',
        border_w_right: '',
        border_w_bottom: '',
        border_w_left: '',
        border_style: 'solid',      // solid | dashed | dotted | double
        border_color: '',
        border_radius: 0,
        shadow: 'none',             // none | sm | md | lg | xl
        // ── Hover (each empty = no hover override) ─────────────────
        hover_bg_color: '',
        hover_border_color: '',
        // Hover border width (uniform across all sides). Empty = no
        // hover change (rest-state widths stay in effect on hover);
        // any integer 0-16 = swap to that width on hover. Pairs well
        // with `border_width: 0` at rest + non-zero on hover so a
        // border appears only on hover.
        hover_border_width: '',
        hover_shadow: '',           // none | sm | md | lg | xl
        hover_lift: false,          // adds translateY(-2px)
        // ── Children (recursive) ───────────────────────────────────
        blocks: [],
      },
      // Hero block — per-instance content + background config. Mirrors
      // the homepage hero's full surface (heading + subheading + tagline,
      // heading/sub typography, dynamic text, desktop+mobile heights, 7
      // background styles, particle overlay, rich CTA button list).
      // Every field is independent of SiteSetting so each page's hero
      // is fully customisable. Visual primitives (.fe-hero, .fe-btn,
      // particle / sinewave / dynbg shells) are reused from the site
      // hero so the rendered block matches the design system without
      // any new stylesheet.
      hero: {
        // ── Content ─────────────────────────────────────────────
        heading: 'New hero',
        subheading: '',
        eyebrow: '',
        tagline_enabled: true,
        // ── Typography ──────────────────────────────────────────
        heading_font: 'fraunces',    // fraunces | inter
        heading_size_pct: 100,       // 50..200
        heading_grad_start: '#0f172a',
        heading_grad_end: '#374151',
        subheading_font: 'inter',    // fraunces | inter
        subheading_size_pct: 100,
        subheading_color: '#475569',
        text_dynamic: false,
        // ── Height ──────────────────────────────────────────────
        height_vh_desktop: 0,        // 0 = auto (padding-derived)
        height_vh_mobile: 0,         // 0 = inherit desktop value
        // ── Background ──────────────────────────────────────────
        bg_style: 'solid',           // frosty | solid | gradient | image | sinewave | video | dynamic
        // Solid + gradient
        bg_color: '',
        bg_color_2: '',
        bg_gradient_angle: 180,
        // Image
        bg_image_src: '',            // /pub/<filename> when uploaded
        bg_image_mode: 'cover',      // cover | tile
        bg_image_scale: 100,
        // Frosty
        bg_hue: 225,
        bg_hue_2: 170,
        bg_blur: 80,
        bg_opacity: 45,
        bg_randomize: false,
        // Sinewave — up to 4 hex stops
        bg_sinewave_colors: ['#16c2ba', '#1883d5', '#5a1ce5', '#0a3eb5'],
        // Video
        bg_video_src: '',
        bg_video_speed: 100,
        // Dynbg — points at a catalog key from app/dynbg/catalog.py
        bg_dynamic_key: '',
        bg_dynbg_config_json: '',
        // ── Particle overlay ───────────────────────────────────
        particle_enabled: false,
        particle_effect: 'stars',    // network | stars | fireflies | bubbles | snow | waves | orbits | rain
        particle_speed: 100,
        particle_size: 100,
        // ── Buttons ────────────────────────────────────────────
        // Each: {id, label, url, style, open_in_new_tab,
        //        icon_before, icon_before_color, icon_before_size,
        //        icon_after, icon_after_color, icon_after_size,
        //        custom_bg_color, custom_text_color}
        // `style` is 'primary' | 'ghost' (matches the homepage).
        buttons: [],
      },
      // Meetings list — mirrors blocks.MEETINGS_DEFAULTS. Each block
      // instance carries its own filter / display config; the page
      // route resolves `meetings_groups` per instance at render time.
      meetings: {
        heading: 'Upcoming Meetings',
        intro: "A quick look at what's on the schedule.",
        filter: 'upcoming_today',   // today_all | upcoming_today | next_24h | next_7_days | this_week | all
        max_count: 6,
        group_by_day: false,
        show_type_chip: true,
        show_schedule: true,
        show_first_n: 3,
        empty_message: 'No meetings scheduled — check back soon.',
        animation: 'fade',         // fade | slide | none
        stagger_ms: 60,
      },
      // Upcoming events — mirrors blocks.EVENTS_DEFAULTS.
      events: {
        heading: 'Upcoming Events',
        intro: '',
        max_count: 6,
        empty_message: 'No upcoming events — check back soon.',
        animation: 'fade',
        stagger_ms: 60,
        show_image: true,
        show_summary: true,
        show_location: true,
      },
      // Features block — heading + subheading + an inline list of
      // {icon, icon_color, icon_size, title, body, href,
      // open_in_new_tab} cards. The dedicated `#page-features-edit-modal`
      // handles add/remove/reorder/edit; this blank just seeds the
      // shape so palette drops produce a valid payload.
      features: {
        heading: 'What we offer',
        subheading: 'Everything a fellowship needs to stay connected and welcoming.',
        items: [],
      },
      // FAQ block — heading + subheading + flat list of
      // {question, answer, icon, icon_size} accordion items.
      // Heading / subheading default to empty so the public partial's
      // fallbacks ("Frequently asked questions" / "Common questions
      // from people…") engage until the admin customises them.
      faq: {
        heading: '',
        subheading: '',
        items: [],
      },
    }[type] || {};
    return { id: uid(), type, data: d };
  }

  // ── Lucide catalog cache (icon block live preview) ────────────────
  // Single-shot fetch keyed off the icon-picker-modal's `data-catalog
  // -url` (the same URL the modal itself uses), so the icon block's
  // preview, the picker modal, and any future consumers all hit the
  // same JSON. Cached as a Promise so concurrent first-renders dedupe.
  let _blockEditorIconCatalog = null;
  let _blockEditorIconCatalogPromise = null;
  function loadBlockEditorIconCatalog() {
    if (_blockEditorIconCatalog) return Promise.resolve(_blockEditorIconCatalog);
    if (_blockEditorIconCatalogPromise) return _blockEditorIconCatalogPromise;
    const modalEl = document.getElementById('icon-picker-modal');
    const url = (modalEl && modalEl.getAttribute('data-catalog-url')) ||
                '/static/vendor/lucide/icons.json';
    _blockEditorIconCatalogPromise = fetch(url, { credentials: 'same-origin' })
      .then(r => r.json())
      .then(data => { _blockEditorIconCatalog = data || { categories: [] }; return _blockEditorIconCatalog; })
      .catch(() => { _blockEditorIconCatalog = { categories: [] }; return _blockEditorIconCatalog; });
    return _blockEditorIconCatalogPromise;
  }
  function findIconPathsInCatalog(catalog, name) {
    if (!catalog || !name) return null;
    for (const cat of catalog.categories || []) {
      for (const ic of cat.icons || []) {
        if (ic && ic.name === name) return ic.paths || null;
      }
    }
    return null;
  }

  window.BlockEditorParts = {
    uid, BLOCK_TYPES, blankBlock, loadBlockEditorIconCatalog, findIconPathsInCatalog,
  };
})();
