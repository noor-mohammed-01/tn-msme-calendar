import districtData from '../data/tamil-nadu-districts.json';
import stateData from '../data/south-india-states.json';

const DISTRICT_ALIASES = {
  kancheepuram: 'kanchipuram',
  tirupattur: 'tirupathur',
  tiruvallur: 'thiruvallur',
  tiruvarur: 'thiruvarur',
  nilgiris: 'thenilgiris',
  thoothukudi: 'tuticorin',
  tuticorin: 'tuticorin',
  viluppuram: 'villupuram',
};

const SVG_W = 600;
const SVG_H = 760;
const PADDING_RATIO = 0.035;

const districtFeatures = districtData.features || [];
const stateFeatures = stateData.features || [];

function normName(value) {
  return String(value == null ? '' : value).toLowerCase().replace(/[^a-z]/g, '');
}

const districtByNameNorm = new Map();
for (const feature of districtFeatures) {
  const name = String((feature.properties && feature.properties.name) || '').trim();
  if (name && !districtByNameNorm.has(normName(name))) districtByNameNorm.set(normName(name), name);
}

const districtAliases = new Map();
for (const [alias, canonical] of Object.entries(DISTRICT_ALIASES)) {
  if (districtByNameNorm.has(normName(canonical))) districtAliases.set(alias, normName(canonical));
}

function canonicalDistrict(raw) {
  let key = normName(raw);
  if (!key || key === 'alltn' || key === 'statewidealltn' || key === 'tamilnadu') return null;
  if (districtAliases.has(key)) key = districtAliases.get(key);
  return districtByNameNorm.has(key) ? districtByNameNorm.get(key) : null;
}

function polygonRings(geometry) {
  if (!geometry) return [];
  const coords = geometry.coordinates || [];
  if (geometry.type === 'Polygon') return coords;
  if (geometry.type === 'MultiPolygon') return coords.flat();
  return [];
}

function mapBounds(rings) {
  let minLon = Infinity;
  let maxLon = -Infinity;
  let minLat = Infinity;
  let maxLat = -Infinity;
  for (const ring of rings) {
    for (const [lon, lat] of ring) {
      if (lon < minLon) minLon = lon;
      if (lon > maxLon) maxLon = lon;
      if (lat < minLat) minLat = lat;
      if (lat > maxLat) maxLat = lat;
    }
  }
  if (!Number.isFinite(minLon)) return { minLon: -180, maxLon: 180, minLat: -90, maxLat: 90 };
  return { minLon, maxLon, minLat, maxLat };
}

const ALL_DISTRICT_POLYS = districtFeatures.map((f) => polygonRings(f.geometry));
const TALU_BOUNDS = mapBounds(ALL_DISTRICT_POLYS.flat());

const TA_VIEWBOX = {
  x: SVG_W * PADDING_RATIO,
  y: SVG_H * PADDING_RATIO,
  width: SVG_W * (1 - PADDING_RATIO * 2),
  height: SVG_H * (1 - PADDING_RATIO * 2),
};

function fitRings(rings, bounds, box) {
  const spanLon = Math.max(bounds.maxLon - bounds.minLon, 1e-9);
  const spanLat = Math.max(bounds.maxLat - bounds.minLat, 1e-9);
  const midLat = (bounds.minLat + bounds.maxLat) / 2;
  const cosMid = Math.cos((midLat * Math.PI) / 180);
  const w = box.width;
  const h = box.height;
  const scaleX = (w / spanLon) * cosMid;
  const scaleY = h / spanLat;
  const scale = Math.min(scaleX, scaleY);
  const offsetX = box.x + (w - spanLon * scale * cosMid) / 2;
  const offsetY = box.y + (h - spanLat * scale) / 2;
  return rings.map((ring) =>
    ring.map(([lon, lat]) => [
      offsetX + (lon - bounds.minLon) * scale * cosMid,
      offsetY + (bounds.maxLat - lat) * scale,
    ])
  );
}

const DISTRICTS_PROJECTED = (() => {
  const raw = districtFeatures.map((feature) => {
    const name = String((feature.properties && feature.properties.name) || '').trim();
    return { name, rings: polygonRings(feature.geometry) };
  });
  return raw.map((d) => ({ name: d.name, rings: fitRings(d.rings, TALU_BOUNDS, TA_VIEWBOX) }));
})();

const DISTRICT_BY_NAME = new Map(DISTRICTS_PROJECTED.map((d) => [d.name, d]));

const DENSITY_BANDS = [
  { min: 0, max: 9 },
  { min: 10, max: 49 },
  { min: 50, max: 149 },
  { min: 150, max: Infinity },
];

function ringToPath(ring) {
  return ring
    .map(([x, y], i) => (i === 0 ? 'M' : 'L') + x.toFixed(2) + ' ' + y.toFixed(2))
    .join(' ') + 'Z';
}

function pathFor(rings) {
  return rings.map(ringToPath).join(' ');
}

function densityTier(count) {
  const n = Number(count) || 0;
  for (const band of DENSITY_BANDS) {
    if (n >= band.min && n <= band.max) return band;
  }
  return DENSITY_BANDS[DENSITY_BANDS.length - 1];
}

function densityFill(count, scheme) {
  const n = Number(count) || 0;
  for (const band of DENSITY_BANDS) {
    if (n >= band.min && n <= band.max) return scheme[band.min] || scheme[0];
  }
  return scheme[0];
}

const districts = DISTRICTS_PROJECTED.map((d) => ({ name: d.name, path: pathFor(d.rings) }));

const districtBounds = DISTRICTS_PROJECTED.map((d) => {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const ring of d.rings) {
    for (const [x, y] of ring) {
      if (x < minX) minX = x;
      if (y < minY) minY = y;
      if (x > maxX) maxX = x;
      if (y > maxY) maxY = y;
    }
  }
  return { name: d.name, minX, minY, maxX, maxY, path: pathFor(d.rings) };
});

const taluPath = pathFor(DISTRICTS_PROJECTED.flatMap((d) => d.rings));

const STATE_TAMIL = stateFeatures.find((f) => String((f.properties && f.properties.name) || '') === 'Tamil Nadu') || null;
const STATE_TAMIL_RINGS = STATE_TAMIL ? polygonRings(STATE_TAMIL.geometry) : [];
function ringAreaDegenerate(ring) {
  if (ring.length < 4) return true;
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const [x, y] of ring) {
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  }
  return (maxX - minX) < 1e-6 || (maxY - minY) < 1e-6;
}
const STATE_TAMIL_USABLE = STATE_TAMIL
  ? STATE_TAMIL_RINGS.some((r) => !ringAreaDegenerate(r))
  : false;
const STATE_TAMIL_BOUNDS = STATE_TAMIL_USABLE ? mapBounds(STATE_TAMIL_RINGS.filter((r) => !ringAreaDegenerate(r))) : TALU_BOUNDS;
const STATE_TAMIL_PROJECTED = STATE_TAMIL_USABLE ? fitRings(STATE_TAMIL_RINGS, STATE_TAMIL_BOUNDS, TA_VIEWBOX) : null;

module.exports = {
  DISTRICT_ALIASES,
  SVG_W,
  SVG_H,
  TA_VIEWBOX,
  districts,
  districtBounds,
  districtByKey: (name) => DISTRICT_BY_NAME.get(name) || null,
  canonicalDistrict,
  densityBands: DENSITY_BANDS,
  densityTier,
  densityFill,
  taluPath,
  // The south-india TN outline is degenerate slivers in the source data, so the
  // district union (taluPath) is used as the coastline silhouette instead.
  stateTamilPath: taluPath,
  stateTamilUsable: false,
  stateOutside: stateFeatures.filter((f) => f !== STATE_TAMIL && f.geometry),
};