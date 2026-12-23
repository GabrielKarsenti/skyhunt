const colors = {
  stone: 0x92979f,
  andesite: 0x858a93,
  diorite: 0xcccdca,
  granite: 0xb88772,
  gravel: 0x978d85,
  coal_ore: 0x606169,
  iron_ore: 0xb09582,
  dirt: 0x926346,
  coarse_dirt: 0x8e603c,
  grass_block: 0x8aaa50,
  sand: 0xf2dfa0,
  sandstone: 0xd7c286,
  podzol: 0x8f643c,
  grass: 0x74a84a,
  snow: 0xf6fbff,
  snow_block: 0xeaf6ff,
  ice: 0x92cced,
  packed_ice: 0x84b7da,
  water: 0x5695d4,
  red_sand: 0xd38449,
  bedrock: 0x535353,
  bamboo: 0x94b44f,
  pumpkin: 0xe99930,
  short_grass: 0x83aa45,
  tall_grass: 0x76a940,
  cobblestone: 0x696f75,
  white_wool: 0xeeeae6,
  yellow_wool: 0xf2c451,
  red_terracotta: 0xab5344,
  terracotta: 0xc48a67,
  clay: 0xc5c6cb,
};
function tone(name, biome) {
  if (name === "grass_block")
    return biome.includes("savanna") ? 0xb2b45a : biome.includes("taiga") ? 0x74a674 : 0x7faf4c;
  if (name.includes("leaves"))
    return name.includes("spruce") ? 0x366954 : name.includes("acacia") ? 0x869743 : 0x56893c;
  if (name.endsWith("log")) return 0x624632;
  if (name.includes("oak") || name.includes("path")) return 0xb29159;
  if (name.includes("moss")) return 0x64834c;
  if (name.includes("ore")) return 0x98857c;
  return colors[name] ?? 0x92876b;
}
function buildMesh(m, terrain, bare = false, gl = true) {
  let [w, h, d] = m.dims,
    wh = w * d,
    N = w * h * d,
    V = new Uint8Array(N),
    encoded = atob(m.data),
    pos = 0;
  const mask = m.palette.map((k, i) => (bare && !terrain.has(k) ? 0 : i)),
    tints = m.palette.map((k) => tone(k, m.biome));
  for (let i = 0; i < encoded.length; ) {
    const kind = encoded.charCodeAt(i++);
    let len = 0,
      b,
      sh = 0;
    do {
      b = encoded.charCodeAt(i++);
      len |= (b & 127) << sh;
      sh += 7;
    } while (b & 128);
    if (mask[kind]) V.fill(kind, pos, pos + len);
    pos += len;
  }
  const offsets = [1, wh, w],
    dim = [w, h, d],
    light = [0.84, 0.67, 1.12, 0.55, 0.91, 0.74];
  const tmp = [],
    faces = [],
    bounds = [];
  const corners = [
    [0, 0],
    [1, 0],
    [1, 1],
    [0, 1],
  ];
  for (let i = 0; i < N; i++) {
    if (!V[i]) continue;
    const x = i % w,
      y = Math.floor(i / wh),
      z = Math.floor(i / w) % d;
    let xyz = [x, y, z],
      edge = false,
      k = m.palette[V[i]],
      tint = tints[V[i]];
    const variation = 0.94 + ((Math.imul(i, 2654435761) >>> 24) / 255) * 0.12;
    for (let f = 0; f < 6; f++) {
      let a = f >> 1,
        sign = f & 1 ? -1 : 1;
      if (xyz[a] + sign >= 0 && xyz[a] + sign < dim[a] && V[i + sign * offsets[a]]) continue;
      edge = true;
      let b = (a + 1) % 3,
        c = (a + 2) % 3;
      const base = xyz.slice();
      if (sign > 0) base[a]++;
      let col = k === "grass_block" && f !== 2 ? 0xa27f51 : tint;
      let weight = light[f] * variation * (0.85 + (0.15 * y) / h);
      const points = corners.map(([u, v]) => {
        let p = base.slice();
        p[b] += u;
        p[c] += v;
        let oc = 0;
        if (xyz[a] + sign >= 0 && xyz[a] + sign < dim[a]) {
          const ib = i + sign * offsets[a],
            db = u ? 1 : -1,
            dc = v ? 1 : -1;
          const okb = xyz[b] + db >= 0 && xyz[b] + db < dim[b],
            okc = xyz[c] + dc >= 0 && xyz[c] + dc < dim[c];
          oc =
            (okb && V[ib + db * offsets[b]] ? 1 : 0) +
            (okc && V[ib + dc * offsets[c]] ? 1 : 0) +
            (okb && okc && V[ib + db * offsets[b] + dc * offsets[c]] ? 1 : 0);
        }
        let s = (weight * (1 - 0.105 * oc)) / 255;
        return [p[0], p[1], p[2], (col >> 16) * s, ((col >> 8) & 255) * s, (col & 255) * s];
      });
      if (gl) {
        for (const j of [0, 1, 2, 0, 2, 3]) tmp.push(...points[j]);
      } else faces.push({ points: points, f: f, center: xyz });
    }
    if (edge) bounds.push(x + 0.5, y + 0.5, z + 0.5);
  }
  return { verts: new Float32Array(tmp), faces, bounds, volume: V };
}
