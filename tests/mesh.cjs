// The same pure voxel builder can be checked with Node, without a browser.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const zlib = require("node:zlib");
const meshSource = fs.readFileSync("src/mesh.js", "utf8");
const build = new Function(meshSource + "\nreturn buildMesh;")();
const bundle = JSON.parse(fs.readFileSync(0, "utf8"));
const terrain = new Set(bundle.terrain);
for (const [i, m] of bundle.models.entries()) {
  const { verts, volume } = build(m, terrain, false, true);
  const counts = new Uint32Array(m.palette.length);
  for (let k of volume) counts[k]++;
  for (let n = 1; n < counts.length; n++) assert.equal(counts[n], m.counts[m.palette[n]]);
  assert.equal(verts.length % 18, 0);
  assert.ok(verts.every(Number.isFinite));
  if (!i) {
    const cut = build(m, terrain, true, false);
    assert.equal(
      cut.volume.reduce((a, b) => a + (b > 0), 0),
      m.terrainBlocks,
    );
    assert.equal(cut.faces.length > 0, true);
    if (process.argv[2])
      render(verts, process.argv[2], Number(process.argv[3] || 0.61), Number(process.argv[4] || 0.4));
  }
  console.log(m.seed, m.connectedBlocks, verts.length / 18, "triangles");
}
// Orthographic depth buffer to export a standalone proof illustration.
function render(v, filename, yaw, pitch) {
  const W = 1800,
    H = 1680;
  const depth = new Float32Array(W * H).fill(-Infinity);
  const rgb = new Uint8ClampedArray(W * H * 3);
  const co = Math.cos(yaw),
    si = Math.sin(yaw),
    cp = Math.cos(pitch),
    sp = Math.sin(pitch);
  const t = new Float32Array(v);
  let x0 = Infinity,
    x1 = -Infinity,
    y0 = Infinity,
    y1 = -Infinity;
  for (let i = 0; i < t.length; i += 6) {
    const x = v[i],
      y = v[i + 1],
      z = v[i + 2];
    t[i] = x * co - z * si;
    t[i + 1] = sp * (si * x + co * z) - cp * y;
    t[i + 2] = cp * (si * x + co * z) + sp * y;
    x0 = Math.min(x0, t[i]);
    x1 = Math.max(x1, t[i]);
    y0 = Math.min(y0, t[i + 1]);
    y1 = Math.max(y1, t[i + 1]);
  }
  const scale = Math.min(W / (x1 - x0), H / (y1 - y0)) * 0.9;
  for (let i = 0; i < t.length; i += 6) {
    t[i] = (t[i] - (x1 + x0) / 2) * scale + W / 2;
    t[i + 1] = (t[i + 1] - (y1 + y0) / 2) * scale + H / 2;
  }
  for (let i = 0; i < W * H; i++) {
    const f = Math.floor(i / W) / H;
    rgb[i * 3] = 171 + 68 * f;
    rgb[i * 3 + 1] = 209 + 38 * f;
    rgb[i * 3 + 2] = 241 + 12 * f;
  }
  for (let i = 0; i < t.length; i += 18) {
    let ax = t[i],
      ay = t[i + 1],
      bx = t[i + 6],
      by = t[i + 7],
      cx = t[i + 12],
      cy = t[i + 13];
    const det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    if (Math.abs(det) < 1e-9) continue;
    for (let y = Math.floor(Math.min(ay, by, cy)); y <= Math.ceil(Math.max(ay, by, cy)); y++) {
      for (let x = Math.floor(Math.min(ax, bx, cx)); x <= Math.ceil(Math.max(ax, bx, cx)); x++) {
        let a = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / det;
        let b = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / det;
        let c = 1 - a - b;
        if (a < -0.00001 || b < -0.00001 || c < -0.00001) continue;
        const q = y * W + x,
          z = a * t[i + 2] + b * t[i + 8] + c * t[i + 14];
        if (z < depth[q]) continue;
        depth[q] = z;
        for (let k = 0; k < 3; k++)
          rgb[q * 3 + k] = 255 * (a * t[i + 3 + k] + b * t[i + 9 + k] + c * t[i + 15 + k]);
      }
    }
  }
  const w = W / 2,
    h = H / 2;
  let raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++)
      for (let c = 0; c < 3; c++) {
        let i = (y * 2 * W + x * 2) * 3 + c;
        raw[y * (w * 3 + 1) + x * 3 + 1 + c] = Math.round(
          (rgb[i] + rgb[i + 3] + rgb[i + W * 3] + rgb[i + W * 3 + 3]) / 4,
        );
      }
  function part(id, b) {
    const data = Buffer.concat([Buffer.from(id), b]);
    let buf = Buffer.alloc(b.length + 12);
    buf.writeUInt32BE(b.length, 0);
    data.copy(buf, 4);
    buf.writeUInt32BE(zlib.crc32(data), 8 + b.length);
    return buf;
  }
  const ih = Buffer.alloc(13);
  ih.writeUInt32BE(w, 0);
  ih.writeUInt32BE(h, 4);
  ih[8] = 8;
  ih[9] = 2;
  fs.writeFileSync(
    filename,
    Buffer.concat([
      Buffer.from("89504e470d0a1a0a", "hex"),
      part("IHDR", ih),
      part("IDAT", zlib.deflateSync(raw)),
      part("IEND", Buffer.alloc(0)),
    ]),
  );
}
