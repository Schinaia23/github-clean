// Lightweight regression for long logs, filtering and session resets. No browser dependency.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
  constructor() { this.children = []; this.dataset = {}; this.listeners = {}; this.style = {}; this.scrollTop = 0; this.scrollHeight = 0; this.clientHeight = 0; }
  append(...items) { for (const item of items) { if (item.fragment) this.append(...item.children); else { this.children.push(item); item.parent = this; } } }
  replaceChildren(...items) { this.children = []; this.append(...items); }
  get childElementCount() { return this.children.length; }
  get firstElementChild() { return this.children[0]; }
  remove() { this.parent.children.splice(this.parent.children.indexOf(this), 1); }
  setAttribute() {}
  removeAttribute() {}
  addEventListener(name, callback) { this.listeners[name] = callback; }
  querySelectorAll() { return []; }
}
const elements = new Map();
const get = id => { if (!elements.has(id)) elements.set(id, new Element()); return elements.get(id); };
let frames = [];
const context = {
  document: {createElement: () => new Element(), createDocumentFragment: () => Object.assign(new Element(), {fragment: true}),
    getElementById: get, querySelector: () => Object.assign(new Element(), {id: 'tab-console'}), body: new Element()},
  window: {}, MutationObserver: class {observe() {}}, ResizeObserver: class {observe() {}},
  requestAnimationFrame: callback => { frames.push(callback); return frames.length; },
  setInterval: () => 1, clearInterval() {}, Date,
};
get('log-filter').value = 'all';
get('show-log').checked = true;
vm.runInNewContext(fs.readFileSync(require('node:path').join(__dirname, '../web/build-view.js'), 'utf8'), context);
const view = context.window.buildView;
const flush = () => { const pending = frames; frames = []; pending.forEach(callback => callback()); };
for (let i = 0; i < 10000; i++) view.append(`line ${i}`);
flush();
assert.equal(get('console').childElementCount, 2000);
assert.equal(get('console').firstElementChild.textContent, 'line 8000\n');
assert.equal(view.text().split('\n').length, 10001);
const retained = get('console').children[1];
view.append('error: regression'); flush();
assert.equal(get('console').firstElementChild, retained, 'existing nodes must not be recreated');
get('log-filter').value = 'error'; get('log-filter').listeners.change(); flush();
assert.equal(get('console').childElementCount, 1);
assert.equal(get('console').firstElementChild.textContent, 'error: regression\n');
view.reset(); view.append('error: new session'); flush();
assert.equal(get('console').childElementCount, 1);
assert.equal(get('console').firstElementChild.textContent, 'error: new session\n');
get('show-log').checked = false;
view.append('error: hidden'); flush();
assert.equal(get('console').childElementCount, 1);
get('show-log').checked = true; get('show-log').listeners.change(); flush();
assert.equal(get('console').childElementCount, 2);
console.log('Build view: long logs, incremental DOM, export, filters, reset and hidden log passed.');
