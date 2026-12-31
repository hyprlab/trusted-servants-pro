// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings > Login Screen > Image: an upload or a pick from the File Browser,
// shown before it is saved. Used by login_appearance.js; changed() is called
// whenever there is another picture, or more is known about it.
"use strict";
window.TSPLoginImage = class {
  constructor(form, changed) {
    const fields = form.elements;
    this.changed = changed;
    this.panel = form.querySelector('[data-la-image]');
    this.thumb = form.querySelector('.la-type-thumb--image');
    this.remove = this.panel.querySelector('[data-la-image-remove]');
    this.upload = fields.login_bg_image;
    this.picked = fields.login_bg_image_id;
    this.clear = fields.login_bg_image_clear;
    this.src = '';  // the picture's address
    this.luminance = null;  // how light it is, once it has loaded
    this.wire(form);
  }

  wire(form) {
    this.panel.querySelector('[data-la-image-upload]').addEventListener('click', () => this.upload.click());
    this.upload.addEventListener('change', () => {
      const file = this.upload.files[0];
      if (!file) return;
      this.picked.value = this.clear.value = '';
      this.show(URL.createObjectURL(file));
    });
    this.panel.querySelector('[data-la-image-pick]').addEventListener('click', () => {
      window.tspPickFile('img', item => this.choose(this.picked, item.id, '/pub/' + encodeURIComponent(item.original_filename)));
    });
    this.remove.addEventListener('click', () => this.choose(this.clear, '1', ''));
    form.addEventListener('settings:saved', e => {
      if (!e.detail) return;
      this.forget();
      this.show(e.detail.image);
    });
  }

  /** Show the saved one. Settings is on every page: only once it can be seen. */
  wake() {
    if (this.awake) return;
    this.awake = true;
    this.show(this.panel.dataset.laImage);
  }

  forget() { this.upload.value = this.picked.value = this.clear.value = ''; }

  // One of the three fields says where the picture comes from.
  choose(field, value, src) {
    this.forget();
    field.value = value;
    this.show(src);
    field.dispatchEvent(new Event('change', { bubbles: true }));
  }

  show(src) {
    if (this.src.startsWith('blob:')) URL.revokeObjectURL(this.src);
    this.src = src;
    this.luminance = null;
    this.remove.hidden = !src;
    if (src) this.thumb.style.setProperty('--la-image', 'url("' + src + '")');
    else this.thumb.style.removeProperty('--la-image');
    this.changed();
    if (src) this.measure(src);
  }

  measure(src) {
    const img = new Image();
    img.onload = () => {
      if (this.src !== src || !img.naturalWidth) return;
      this.luminance = window.tspLoginInk.ofImage(img);
      this.changed();
    };
    img.src = src;
  }
};
