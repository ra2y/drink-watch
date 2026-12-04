const assert = require('node:assert');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync('dashboard/zone_editor/index.html', 'utf8').split('<script>')[1].split('</script>')[0];
const nodes = {};
const context2d = { clearRect() {}, drawImage() {}, beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, stroke() {}, arc() {}, fill() {} };
for (const id of ['canvas', 'till', 'drink', 'clear', 'save', 'fullscreen', 'message']) nodes[id] = { className: '', textContent: '' };
nodes.canvas.getContext = () => context2d;
let listener;
const images = [];
class Image {
  constructor() { images.push(this); }
  set src(value) { this.url = value; }
}
const window = { addEventListener(type, handler) { listener = handler; }, parent: { postMessage() {} } };
const document = { getElementById: id => nodes[id], body: { scrollHeight: 100 } };
vm.runInNewContext(source, { Image, window, document, Math });
const render = image => listener({ data: { type: 'streamlit:render', args: { image, width: 10, height: 10, zones: { till_zone: [], drink_zone: [] } } } });
render('first');
render('second');
render('latest');
assert.equal(images.length, 1, 'new frames must not cancel the frame being decoded');
images[0].onload();
assert.equal(images.length, 2);
assert.equal(images[1].url, 'data:image/jpeg;base64,latest');
images[1].onload();
