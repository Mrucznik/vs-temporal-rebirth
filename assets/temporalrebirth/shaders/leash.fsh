#version 330 core

in vec2 uv;
in vec3 farPoint;

out vec4 outColor;

uniform sampler2D sceneColor;
uniform sampler2D sceneDepth;
uniform mat4 inverseViewProjection;
uniform vec3 camera;
uniform float time;

uniform int shape;       // 0: a sphere, 1: land claims (boxes)
uniform vec3 fromCenter; // sphere: the camera, seen from the middle of the sphere
uniform float outside;   // sphere: its distance from the middle squared, minus the radius squared
uniform int boxCount;    // boxes: how many (at most 8), corners seen from the camera, already drawn a little beyond
uniform vec4 boxMin[8];
uniform vec4 boxMax[8];
uniform vec3 anchor;     // boxes: a fixed point of the world, seen from the camera, so the pattern stays on the walls
uniform vec3 player;     // seen from the camera
uniform float wallDist;  // how far the player is from it
uniform vec4 hit0;       // seen from the camera; w = seconds ago, negative = none
uniform vec4 hit1;
uniform vec4 hit2;

#include noise3d.ash

// Rift, contour lines and buried gears in one: from afar faint contour lines of a moving map whose rings bend around
// small buried temporal gears; closer, the gears turn faster and the lines crowd; in the last blocks rift smoke and its
// hair-like strands take the wall. Bolts strike in random places and directions, more of them near the ghost.
// The noise is taken in 3D on the wall itself, so it has no seams and no poles; only the gears sit on a flat grid of the
// wall, which a sphere has to wrap (they fade out at its top and bottom, where the grid would pinch).
// Contours after Radiant's Topographic by Paul Bakaus (MIT); SDF and warping after Inigo Quilez (MIT).

const float PI = 3.14159265;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

float sceneDistance() {
	vec4 p = inverseViewProjection * vec4(uv * 2.0 - 1.0, texture(sceneDepth, uv).r * 2.0 - 1.0, 1.0);
	return length(p.xyz / p.w - camera);
}

// How stirred up the wall is around a place where the ghost pushed into it: strong for a block or two around it and
// fading over a second and a half. The ghost keeps re-hitting the wall while it pushes, so this stays up while it does.
float pushOf(vec4 hit, vec3 p) {
	if (hit.w < 0.0) return 0.0;
	return exp(-distance(p, hit.xyz) * 0.7) * exp(-hit.w * 1.6);
}

float glowOf(vec4 hit, vec3 p) {
	if (hit.w < 0.0) return 0.0;
	float r = distance(p, hit.xyz);
	float ring = (r - 0.15 - hit.w * 2.4) / (0.10 + hit.w * 0.22);
	return exp(-ring * ring) * exp(-hit.w * 1.5) + 0.8 * exp(-r * r * 2.5) * exp(-hit.w * 4.0);
}

// Signed distance to a toothed disc of radius 1 turned by `turn` (after Inigo Quilez's 2D distance functions, MIT).
float gearSdf(vec2 p, float turn, float teeth, float holes) {
	float r = length(p);
	float a = atan(p.y, p.x) + turn;
	float tooth = clamp(cos(a * teeth) * 3.0, -1.0, 1.0) * 0.5 + 0.5;
	return r - (0.78 + 0.16 * tooth);
}

// A blocky temporal gear like a pixel-art item: the gear's own square grid of 10 x 10 pixels, square teeth, a rim, a hub
// and three spokes. x: 1 on a lit pixel of the outline, y: 1 inside the gear.
vec2 gearPixels(vec2 p, float turn) {
	vec2 q = (floor(p * 5.0) + 0.5) / 5.0;
	float r = length(q);
	float a = atan(q.y, q.x) + turn;
	float tooth = step(0.0, cos(a * 8.0));
	float outer = 0.62 + 0.26 * tooth;
	float rim = step(r, outer) * step(0.5, r);
	float hub = step(r, 0.2);
	float spoke = step(abs(sin(a * 3.0)) * r, 0.09) * step(r, 0.5);
	return vec2(max(max(rim, hub), spoke), step(r, outer));
}

// Two directions along the wall at a point with this outward normal: sideways (level) and up the wall.
void tangents(vec3 n, out vec3 e, out vec3 u) {
	vec3 side = cross(vec3(0.0, 1.0, 0.0), n);
	e = dot(side, side) > 1e-4 ? normalize(side) : vec3(1.0, 0.0, 0.0);
	u = cross(n, e);
}

void main() {
	vec3 dir = normalize(farPoint - camera);
	float t;
	vec3 n;  // the wall's normal where the ray meets it, pointing out
	vec3 q;  // that point in world-fixed coordinates (blocks)
	vec2 g;  // and on the gears' flat grid of the wall (blocks)
	vec3 e, u; // the grid's directions there
	float pole = 1.0; // 0 where a sphere's grid pinches

	if (shape == 0) {
		float b = dot(fromCenter, dir);
		// The look is drawn a little beyond the real barrier: the ghost is stopped a little inside it (LeashGuard), so a
		// wall drawn at the barrier itself could still end up behind the camera.
		const float beyondBy = 0.3;
		float realRadius = sqrt(max(dot(fromCenter, fromCenter) - outside, 0.0));
		float shown = realRadius + beyondBy;
		float outsideShown = dot(fromCenter, fromCenter) - shown * shown;
		float disc = b * b - outsideShown;
		if (disc <= 0.0) discard;
		float s = sqrt(disc);
		// The nearest point of the sphere ahead, written so that nothing large cancels out.
		if (outsideShown <= 0.0) t = b > 0.0 ? -outsideShown / (b + s) : s - b;
		else if (b < 0.0) t = outsideShown / (s - b);
		else discard;
		q = fromCenter + dir * t;
		n = q / max(length(q), 1e-4);
		// Around (arc length, wrapping cleanly into a whole number of gear cells) and up.
		float around = max(4.0, floor(2.0 * PI * realRadius / 0.35)) * 0.35;
		g = vec2(atan(q.z, q.x) / (2.0 * PI) * around, q.y);
		tangents(n, e, u);
		e = -e; // the grid's "around" turns the other way
		u = vec3(0.0, 1.0, 0.0);
		pole = 1.0 - smoothstep(0.78, 0.92, abs(n.y));
	} else {
		// Leaving the land claims: from the box the ray is in to its far side; if another box goes on from there, through
		// that one too, until the ray is out of all of them.
		t = 0.0;
		n = vec3(0.0, 1.0, 0.0);
		bool found = false;
		vec3 inv = 1.0 / dir;
		for (int hop = 0; hop < 8; hop++) {
			vec3 at = dir * t;
			float best = t;
			vec3 bestN = vec3(0.0);
			for (int i = 0; i < 8; i++) {
				if (i >= boxCount) break;
				vec3 lo = boxMin[i].xyz, hi = boxMax[i].xyz;
				if (any(lessThan(at, lo - 0.02)) || any(greaterThan(at, hi + 0.02))) continue;
				vec3 far3 = max(lo * inv, hi * inv);
				float exitT = min(min(far3.x, far3.y), far3.z);
				if (exitT > best) {
					best = exitT;
					bestN = far3.x == exitT ? vec3(sign(dir.x), 0.0, 0.0) : far3.y == exitT ? vec3(0.0, sign(dir.y), 0.0) : vec3(0.0, 0.0, sign(dir.z));
				}
			}
			if (best <= t + 1e-4) break;
			t = best;
			n = bestN;
			found = true;
		}
		if (!found) discard;
		q = dir * t - anchor;
		if (abs(n.x) > 0.5) { g = q.zy; e = vec3(0.0, 0.0, 1.0); }
		else if (abs(n.y) > 0.5) { g = q.xz; e = vec3(1.0, 0.0, 0.0); }
		else { g = q.xy; e = vec3(1.0, 0.0, 0.0); }
		u = abs(n.y) > 0.5 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
	}

	float behind = sceneDistance() - t;
	if (behind < 0.0) discard;

	vec3 p = dir * t;
	float away = length(p - player);
	float glow = min(1.3, glowOf(hit0, p) + glowOf(hit1, p) + glowOf(hit2, p));
	float push = min(1.0, pushOf(hit0, p) + pushOf(hit1, p) + pushOf(hit2, p));
	// The same for the whole wall at once (only how long ago), for things that must not differ between pixels.
	float pushNow = max(max(hit0.w < 0.0 ? 0.0 : exp(-hit0.w * 1.6), hit1.w < 0.0 ? 0.0 : exp(-hit1.w * 1.6)), hit2.w < 0.0 ? 0.0 : exp(-hit2.w * 1.6));
	float stir = smoothstep(0.05, 0.35, push);

	// How far the ghost is from the wall: beyond 50 blocks nothing shows.
	float wall = wallDist;
	float appear = 1.0 - smoothstep(40.0, 50.0, wall);
	if (appear <= 0.0 && glow < 0.01) discard;
	// 1 touching the wall, 0 from 20 blocks in.
	float approach = 1.0 - smoothstep(1.0, 20.0, wall);
	// How close this point of the wall is to the ghost.
	float near = 1.0 - smoothstep(1.5, 9.0 + 8.0 * approach, away);
	float far = 1.0 - smoothstep(40.0, 80.0, t);

	// Everything moves smoothly: no jumps in time.
	float clock = time;
	// Time moves the noise through space, slowly and not along any wall, so the pattern changes rather than slides.
	vec3 drift = vec3(0.031, 0.017, -0.023);
	float closeness = 1.0 - smoothstep(0.4, 1.3, wall); // practically only within a block of the wall
	float show = appear * near * (0.2 + 0.8 * approach);
	#define FBM(P) (valuenoise(P) * 0.5 + valuenoise((P) * 2.03 + 3.1) * 0.25 + valuenoise((P) * 4.01 + 7.7) * 0.125 + valuenoise((P) * 8.05 + 1.3) * 0.0625)
	// The warp only bends the map, so its two coarse octaves are enough (the fine ones add 0.19 at most, scaled to 0.15).
	#define FBM2(P) (valuenoise(P) * 0.5 + valuenoise((P) * 2.03 + 3.1) * 0.25 + 0.09375)

	// The map: slow noise, with small buried gears (0.35 blocks apart) pulling the height down, so rings bend round them.
	vec3 pt = q * 0.22 + drift * clock * 1.3;
	// Two warps are enough; the third direction takes their difference, so no wall facing an axis loses its warp.
	float wa = FBM2(pt + 5.2), wb = FBM2(pt + 1.3);
	float h = FBM(pt + (vec3(wa, wb, 0.47 + (wa - wb) * 0.7) - 0.47) * 0.8);
	float speed = mix(0.08, 1.6, approach * approach);
	// The gears are drawn through a crawling distortion, so their outlines bend, smear and twitch like seen through a rift.
	vec2 gw = g + (vec2(valuenoise(q * 1.7 + drift * time * 11.0), valuenoise(q * 1.7 + 9.0 + drift * time * 11.0)) - 0.5) * 0.22
		+ (vec2(valuenoise(q * 6.0 + drift * time * 35.0), valuenoise(q * 6.0 + 4.0 + drift * time * 35.0)) - 0.5) * 0.05;
	vec2 gc = floor(gw / 0.35), gf = fract(gw / 0.35) - 0.5;
	float gearField = 9.0, gearOn = 0.0, gearIn = 0.0, gearSpin = 0.0;
	vec2 gearCentre = vec2(1e5);
	// Away from the ghost the gears are not drawn (only show makes them seen), but they still bend the lines and the smoke.
	bool drawn = show > 0.0;
	if (pole > 0.0) {
		for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
			vec2 c = gc + vec2(i, j);
			if (hash(c + 23.0) > 0.35 + 0.5 * stir) continue; // more gears wake up where the ghost pushes
			vec2 o = vec2(i, j) + (vec2(hash(c), hash(c + 11.0)) - 0.5) * 0.4 - gf;
			float spin = (hash(c + 5.0) < 0.5 ? 1.0 : -1.0) * time * speed;
			// Jerks back and forth: noise over time only, from two hashes (a 3D noise at a whole cell is the same thing, dearer).
			float jt = time * 0.8, jf = fract(jt);
			spin += (mix(hash(c + floor(jt) * 1.618), hash(c + floor(jt + 1.0) * 1.618), jf * jf * (3.0 - 2.0 * jf)) - 0.5) * 0.9;
			// Where the ghost pushes they whirl (a whole turn is seamless, so the turn can be taken from fract) and rattle.
			spin += stir * (hash(c + 5.0) < 0.5 ? 1.0 : -1.0) * fract(time * 1.3) * 6.2831853 + push * sin(time * 37.0 + hash(c) * 6.0) * 0.5;
			// Each gear its own size, from a tenth to a half of the full size.
			float size = mix(0.1, 0.5, hash(c + 31.0)) * (1.0 + 0.7 * stir);
			vec2 at = -o * 2.0 / size;
			float r = length(at);
			// The disc reaches 0.94 at most: a gear that cannot come nearer than the nearest so far needs no distance.
			if ((r - 0.94) * 0.12 * size < gearField) {
				float d = gearSdf(at, spin, 10.0, 4.0) * 0.12 * size;
				if (d < gearField) { gearField = d; gearSpin = spin; gearCentre = g - o * 0.35; }
			}
			// Its pixels reach 0.88 plus half a pixel's diagonal.
			if (drawn && r <= 1.03) {
				vec2 px = gearPixels(at, spin);
				gearOn = max(gearOn, px.x); gearIn = max(gearIn, px.y);
			}
		}
		gearOn *= pole; gearIn *= pole;
		gearField = mix(9.0, gearField, pole);
	}
	float field = h - 0.05 * smoothstep(0.2, 0.0, gearField);
	float density = 9.0 + 14.0 * approach + 22.0 * stir;
	float level = field * density - time * 2.5 * stir;
	float width = fwidth(level) * 1.2 + 0.02;
	float iso = smoothstep(width, 0.0, min(fract(level), 1.0 - fract(level)));
	float major = smoothstep(width * 1.5, 0.0, min(fract(level / 5.0), 1.0 - fract(level / 5.0)) * 5.0);
	float gearLine = gearOn * show;
	float lines_ = (iso * 0.55 + major * 0.45) * (0.15 * appear * far + show);
	// Seen at a grazing angle the lines crowd into a dotted haze (moire): fade them where a pixel spans several lines.
	lines_ *= 1.0 - smoothstep(0.25, 0.6, fwidth(level));
	// The rings that crowd round each gear are dimmer, so the gears stay the thing to see.
	lines_ *= 1.0 - 0.45 * smoothstep(0.18, 0.0, gearField);

	// Domain-warped noise, so the smoke never looks like cells or a grid.
	float scale = 0.5;
	// The smoke is dragged round the nearest gear as it turns, and gathers on the gears.
	float pull = smoothstep(0.25, 0.0, gearField);
	vec2 rel = g - gearCentre;
	float swirl = gearSpin * 0.35 * pull;
	vec2 turned = vec2(cos(swirl) * rel.x - sin(swirl) * rel.y, sin(swirl) * rel.x + cos(swirl) * rel.y) - rel;
	turned *= step(gearCentre.x, 1e4);
	vec3 qs = q + e * turned.x + u * turned.y;
	vec3 p3 = qs * scale + drift * clock * 2.3;
	vec2 warp = vec2(valuenoise(p3 + 3.1), valuenoise(p3 + 7.7)) - 0.5;
	vec3 w3 = qs * scale + (e * warp.x + u * warp.y) * 1.6 + drift * clock * 3.2;
	float n0 = valuenoise(w3);
	float smoke = n0 * 0.55 + valuenoise(w3 * 2.3 + 5.0) * 0.3 + valuenoise(w3 * 5.1 + 9.0) * 0.15;
	// Which way the smoke thins out: the strands run along it, out of the smoke, like the hairs around a rift.
	float hs = 0.15 * scale;
	vec2 grad = vec2(valuenoise(w3 + e * hs) - n0, valuenoise(w3 + u * hs) - n0);
	vec2 along = normalize(grad + 1e-5), across = vec2(-along.y, along.x);
	// How much of the wall the rift takes: nothing from afar, most of it right at the wall.
	float take = appear * near * (0.1 + 0.9 * closeness);
	float smokeLevel = smoke * 0.8 + take * 0.62 - 0.6 + 0.18 * pull * take + 0.45 * push;
	float fill = smoothstep(0.0, 0.10, smokeLevel);
	float rim = smoothstep(-0.25, 0.0, smokeLevel) * (1.0 - fill);
	// Dark strands reaching out from the smoke, like the hairs around a rift.
	float hairNoise = valuenoise(vec3(dot(qs, e * across.x + u * across.y) * 2.5, dot(qs, e * along.x + u * along.y) * 0.25, clock * 0.2));
	// Thin and faint: thick near-black strands read as black smears. Faded where the noise is stretched (grazing angles).
	float hair = smoothstep(0.02, 0.0, abs(hairNoise - 0.5)) * rim * 0.6 * (1.0 - smoothstep(0.015, 0.06, fwidth(hairNoise)));
	// The world behind bends and rusts near the smoke (the rift's sepia, darkened).
	vec2 bend = warp * 0.05 * (rim + fill) + vec2(valuenoise(q * 3.0 + drift * clock * 32.0) - 0.5) * 0.01 * rim;
	vec3 seen;
	if (push > 0.004) {
		bend += vec2(valuenoise(q * 4.0 + drift * time * 190.0) - 0.5) * 0.03 * push;
		vec2 split = vec2(0.006, 0.002) * push;
		bend += (vec2(valuenoise(q * 9.0 + drift * time * 380.0), valuenoise(q * 9.0 + 3.0 + drift * time * 380.0)) - 0.5) * 0.02 * push;
		seen = vec3(texture(sceneColor, clamp(uv + bend + split, 0.001, 0.999)).r,
			texture(sceneColor, clamp(uv + bend, 0.001, 0.999)).g,
			texture(sceneColor, clamp(uv + bend - split, 0.001, 0.999)).b);
	} else seen = texture(sceneColor, clamp(uv + bend, 0.001, 0.999)).rgb;
	float lum = dot(seen, vec3(0.30, 0.59, 0.11));
	vec3 rust = vec3(lum * 1.05, lum * 0.62, lum * 0.42) * 0.55;
	// Inside, the smoke still churns: dark maroon swirls over near-black, never a flat fill.
	float churn = valuenoise(w3 * 3.0 + drift * clock * 13.0);
	vec3 core = mix(vec3(0.16, 0.035, 0.025), vec3(0.015, 0.004, 0.004), smoothstep(0.0, 0.35, smokeLevel) * (0.6 + 0.4 * churn));
	core = mix(core, vec3(0.45, 0.10, 0.03) * (0.6 + 0.8 * churn), push * 0.7);
	vec3 rgb = mix(seen, rust, rim * 0.8);
	rgb = mix(rgb, core, fill * 0.5);
	rgb = mix(rgb, vec3(0.14, 0.04, 0.025), hair);
	// From about 4 blocks the barrier grows less see-through where the ghost is: a dark rift veil over the world close to
	// it, with the lines, gears and bolts still drawn on top. Farther along the wall it stays clear.
	float solid = (1.0 - smoothstep(0.5, 4.0, wall)) * appear * (1.0 - smoothstep(3.0, 9.0, away));
	rgb = mix(rgb, vec3(0.085, 0.022, 0.016), solid * 0.65);

	// Bolts: each on a fixed cell of the wall (5 blocks; the wall's own grid g, so they stay where they struck while the
	// player moves and never stretch over a wall at another angle), seen only near the ghost and more often the closer it
	// is. Each is a jagged path between two random points that tapers towards its end, with a soft glow and a fainter twin.
	const float CELL = 5.0;
	vec2 lp = g;
	vec2 cell = floor(lp / CELL);
	float bolt = 0.0, boltGlow = 0.0;
	float chance = 0.2 + 0.5 * approach * approach + 0.3 * pushNow;
	for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
		vec2 c = cell + vec2(i, j);
		float rate = 0.6 + 0.5 * hash(c + 1.7);
		float phase = hash(c + 8.3);
		float slot = floor(clock * rate + phase);
		float life = fract(clock * rate + phase);
		vec2 key = c * 1.31 + slot * 0.173;
		if (hash(key + 3.0) > chance) continue;
		vec2 a = (c + vec2(hash(key + 9.0), hash(key + 4.0))) * CELL;
		float ang = hash(key + 7.0) * 6.2831;
		vec2 bEnd = a + vec2(cos(ang), sin(ang)) * (2.0 + 3.0 * hash(key + 2.0));
		vec2 ab = bEnd - a; float len = length(ab); vec2 bdir = ab / len, nrm = vec2(-bdir.y, bdir.x);
		float s = dot(lp - a, bdir) / len;
		if (s <= -0.02 || s >= 1.0) continue;
		float off = dot(lp - a, nrm);
		// The path strays 0.6 at most; past 1.5 its glow is under 0.002.
		if (abs(off) > 1.5) continue;
		float seed = hash(key + 5.0) * 50.0;
		float span = smoothstep(-0.02, 0.06, s) * (1.0 - smoothstep(0.8, 1.0, s));
		float jag = ((valuenoise(vec3(s * len * 2.2, slot, seed)) - 0.5) * 0.9 + (valuenoise(vec3(s * len * 8.0, slot, seed + 2.0)) - 0.5) * 0.25) * sin(s * 3.14159);
		float dx = abs(off - jag);
		float twin = abs(off - jag * 0.8 - 0.18);
		float taper = mix(0.06, 0.004, s);
		float fade = (1.0 - smoothstep(0.3, 1.0, life)) * (0.7 + 0.3 * sin(life * 60.0 + seed));
		bolt = max(bolt, (smoothstep(taper, 0.0, dx) + smoothstep(taper * 0.6, 0.0, twin) * 0.35) * span * fade);
		boltGlow = max(boltGlow, exp(-dx * 4.0) * span * fade * 0.6);
	}
	// Near the ghost only, and not where a sphere's grid pinches.
	float boltNear = (1.0 - smoothstep(4.0, 14.0, away)) * pole;
	bolt *= boltNear; boltGlow *= boltNear;
	bolt *= appear; boltGlow *= appear;

	// Contour lines in the rift smoke's dark maroon instead of glowing orange; the major ones a touch warmer.
	rgb = mix(rgb, mix(vec3(0.12, 0.025, 0.018), vec3(0.24, 0.06, 0.03), major), lines_ * 0.8 * (1.0 - fill));
	// Inside each gear the picture is a little darker.
	float inside = gearIn * show;
	rgb *= 1.0 - 0.3 * inside * (1.0 - fill);
	// Gears in dark rusty brown, laid over the picture rather than lit up.
	rgb = mix(rgb, vec3(0.26, 0.10, 0.04), gearLine * 0.85 * (1.0 - fill));
	// Bolts in the orange the gear lines once had.
	rgb = mix(rgb, vec3(1.0, 0.55, 0.22), bolt);
	rgb += vec3(0.75, 0.32, 0.12) * boltGlow;
	// Its own faint embers near the ghost and where it is hit: in a dark cave there is nothing behind it to bend.
	float ember = appear * (1.0 - smoothstep(2.0, 10.0, away)) * (0.3 + 0.7 * approach);
	rgb += vec3(0.55, 0.16, 0.06) * ((lines_ * 0.25 + gearLine * 0.4 + rim * 0.12) * ember + glow * 0.5);
	// Pushed: the gears and lines around the spot flare up in the bolts' orange.
	vec3 flare = vec3(1.0, 0.55, 0.22);
	rgb += (hash(floor(gl_FragCoord.xy * 0.5) + floor(time * 30.0)) - 0.5) * 0.18 * push; // static
	rgb = mix(rgb, flare, clamp(gearLine * push * 1.2 + lines_ * push * 0.9, 0.0, 1.0));
	float alpha = solid * 0.65 + fill * 0.45 + rim * 0.5 + hair + lines_ * 0.8 + gearLine * (0.7 + push) + inside * 0.2 + bolt + boltGlow * 0.5 + glow * 0.9;
	float alpha_ = clamp(alpha, 0.0, 1.0);
	alpha_ *= mix(0.85, 1.0, smoothstep(0.3, 2.0, t));
	alpha_ *= smoothstep(0.0, 0.06, behind);
	if (alpha_ < 0.004) discard;
	outColor = vec4(rgb, alpha_);
}
