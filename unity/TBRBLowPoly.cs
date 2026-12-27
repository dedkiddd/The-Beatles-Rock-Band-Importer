// Fewer triangles for the Quest copy. Points are only ever dropped, never moved or made up: each one that goes is pulled onto a
// neighbour that stays. So texture coordinates, bone weights and face shapes stay exactly the game's, and seams stay shut.
// No Unity in here, only numbers.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;

public static class TBRBLowPoly
{
    // p: xyz, nm: normals, uv: xy, wb/ww: four bones and weights each (or null), keep: points that must stay (or null). Returns the new triangles
    public static int[][] Run(float[] p, float[] nm, float[] uv, int[] wb, float[] ww, int[][] parts, bool[] keep, int target)
    {
        int nv = p.Length / 3, nt = 0; foreach (var t in parts) nt += t.Length / 3;
        var tri = new int[nt * 3]; var part = new int[nt]; int k = 0;
        for (int s = 0; s < parts.Length; s++) for (int i = 0; i < parts[s].Length; i += 3, k++) { for (int c = 0; c < 3; c++) tri[k * 3 + c] = parts[s][i + c]; part[k] = s; }

        // points in the same place are one point (g), with a corner for each texture coordinate or normal
        var g = new int[nv]; var at = new Dictionary<(float, float, float), int>(); var pos = new List<double>();
        for (int v = 0; v < nv; v++)
        {
            var key = (p[v * 3], p[v * 3 + 1], p[v * 3 + 2]); int id;
            if (!at.TryGetValue(key, out id)) { at[key] = id = pos.Count / 3; pos.Add(key.Item1); pos.Add(key.Item2); pos.Add(key.Item3); }
            g[v] = id;
        }
        int ng = pos.Count / 3; var P = pos.ToArray(); var gone = new bool[nt]; int alive = nt;
        var use = new List<int>[ng]; for (int i = 0; i < ng; i++) use[i] = new List<int>();
        var twice = new HashSet<((int, int, int), int)>();
        for (int t = 0; t < nt; t++)
        {
            int a = g[tri[t * 3]], b = g[tri[t * 3 + 1]], c = g[tri[t * 3 + 2]];
            // some of the game's meshes have the same triangle twice (John's third Pepper trousers and shoes)
            int m = Math.Min(a, Math.Min(b, c)); var one = m == a ? (a, b, c) : m == b ? (b, c, a) : (c, a, b);
            if (a == b || b == c || a == c || !twice.Add((one, part[t]))) { gone[t] = true; alive--; continue; }
            use[a].Add(t); use[b].Add(t); use[c].Add(t);
        }
        var stay = new bool[ng]; if (keep != null) for (int v = 0; v < nv; v++) if (keep[v]) stay[g[v]] = true;
        var some = new int[ng]; for (int v = nv - 1; v >= 0; v--) some[g[v]] = v;                 // any corner, for the bone weights

        // how far a point may be from the surfaces it stood for
        var Q = new double[ng * 10]; var area = new double[ng];
        Action<int, double, double, double, double, double> plane = (i, x, y, z, d, w) =>
        {
            int o = i * 10; Q[o] += w * x * x; Q[o + 1] += w * x * y; Q[o + 2] += w * x * z; Q[o + 3] += w * x * d; Q[o + 4] += w * y * y; Q[o + 5] += w * y * z; Q[o + 6] += w * y * d; Q[o + 7] += w * z * z; Q[o + 8] += w * z * d; Q[o + 9] += w * d * d;
        };
        Func<int, double, double, double, double> far = (i, x, y, z) =>
        {
            int o = i * 10; return Q[o] * x * x + 2 * Q[o + 1] * x * y + 2 * Q[o + 2] * x * z + 2 * Q[o + 3] * x + Q[o + 4] * y * y + 2 * Q[o + 5] * y * z + 2 * Q[o + 6] * y + Q[o + 7] * z * z + 2 * Q[o + 8] * z + Q[o + 9];
        };
        var n = new double[3]; var n2 = new double[3];
        for (int t = 0; t < nt; t++)
        {
            if (gone[t]) continue; int a = g[tri[t * 3]], b = g[tri[t * 3 + 1]], c = g[tri[t * 3 + 2]];
            double A = Normal(P, a, b, c, n); if (A < 1e-14) continue;
            double d = -(n[0] * P[a * 3] + n[1] * P[a * 3 + 1] + n[2] * P[a * 3 + 2]);
            foreach (int i in new[] { a, b, c }) { plane(i, n[0], n[1], n[2], d, A); area[i] += A; }
        }
        // open edges and seams get a wall, so their outline holds
        var seen = new Dictionary<long, int>(); var edge = new Dictionary<long, int>();
        for (int t = 0; t < nt; t++) if (!gone[t]) for (int c = 0; c < 3; c++) { long e = Key(g[tri[t * 3 + c]], g[tri[t * 3 + (c + 1) % 3]]); int m; edge.TryGetValue(e, out m); edge[e] = m + 1; if (!seen.ContainsKey(e)) seen[e] = t; }
        for (int t = 0; t < nt; t++)
        {
            if (gone[t]) continue;
            for (int c = 0; c < 3; c++)
            {
                int va = tri[t * 3 + c], vb = tri[t * 3 + (c + 1) % 3], a = g[va], b = g[vb]; long e = Key(a, b); bool open = edge[e] == 1; int o = seen[e]; double w = 0;
                if (open) w = 6;
                else if (o != t && (part[o] != part[t] || !SameUv(uv, tri, o, va, g, a) || !SameUv(uv, tri, o, vb, g, b))) w = 1.5;
                if (w == 0) continue;
                double A = Normal(P, a, b, g[tri[t * 3 + (c + 2) % 3]], n); if (A < 1e-14) continue;
                double ex = P[b * 3] - P[a * 3], ey = P[b * 3 + 1] - P[a * 3 + 1], ez = P[b * 3 + 2] - P[a * 3 + 2], L = ex * ex + ey * ey + ez * ez;
                double x = ey * n[2] - ez * n[1], y = ez * n[0] - ex * n[2], z = ex * n[1] - ey * n[0], l = Math.Sqrt(x * x + y * y + z * z); if (l < 1e-12) continue; x /= l; y /= l; z /= l;
                double d = -(x * P[a * 3] + y * P[a * 3 + 1] + z * P[a * 3 + 2]); plane(a, x, y, z, d, w * L); plane(b, x, y, z, d, w * L);
            }
        }

        // a millimetre is nothing on a sleeve and everything on a button: damage counts against the size of the loose piece it's on
        var root = new int[ng]; for (int i = 0; i < ng; i++) root[i] = i; Func<int, int> top = i => { while (root[i] != i) i = root[i] = root[root[i]]; return i; };
        for (int t = 0; t < nt; t++) if (!gone[t]) { int a = top(g[tri[t * 3]]); root[top(g[tri[t * 3 + 1]])] = a; root[top(g[tri[t * 3 + 2]])] = top(a); }
        var lo = new double[ng * 3]; var hi = new double[ng * 3]; for (int i = 0; i < ng * 3; i++) { lo[i] = 1e9; hi[i] = -1e9; }
        for (int i = 0; i < ng; i++) { int r0 = top(i); for (int c = 0; c < 3; c++) { lo[r0 * 3 + c] = Math.Min(lo[r0 * 3 + c], P[i * 3 + c]); hi[r0 * 3 + c] = Math.Max(hi[r0 * 3 + c], P[i * 3 + c]); } }
        double all = 0; for (int i = 0; i < ng; i++) if (root[i] == i) all = Math.Max(all, Size(lo, hi, i));
        var care = new double[ng]; for (int i = 0; i < ng; i++) { double x = all / Math.Max(1e-12, Size(lo, hi, top(i))); care[i] = x; }

        var hop = new Dictionary<int, int>(); var stamp = new int[ng]; var heap = new Heap();
        Action<int> look = u =>
        {
            stamp[u]++; if (stay[u] || use[u].Count == 0) return; double best = double.MaxValue; int to = -1;
            foreach (int w in Around(use[u], tri, g, u))
            {
                double x = P[w * 3], y = P[w * 3 + 1], z = P[w * 3 + 2], dx = x - P[u * 3], dy = y - P[u * 3 + 1], dz = z - P[u * 3 + 2], len = dx * dx + dy * dy + dz * dz;
                double c = Math.Max(0, far(u, x, y, z)) + Math.Max(0, far(w, x, y, z)) + len * area[u] * 1e-3;
                if (wb != null) { double k2 = Bend(wb, ww, some[u], some[w]); c += len * area[u] * k2 * k2 * .06; }                // joints need their rows of points to bend
                c *= care[u]; if (c >= best) continue;
                hop.Clear(); if (!Can(u, w, use, tri, part, gone, g, P, uv, n, n2, hop)) continue;
                c += Smudge(u, w, use, tri, g, P, nm, n, hop) * .2 * care[u]; if (c < best) { best = c; to = w; }
            }
            if (to >= 0) heap.Push(best, u, to, stamp[u]);
        };
        for (int u = 0; u < ng; u++) look(u);
        var move = new Dictionary<int, int>();
        while (alive > target && heap.Count > 0)
        {
            var h = heap.Pop(); int u = h.u, w = h.w; if (h.stamp != stamp[u] || use[u].Count == 0) continue;
            move.Clear(); if (use[w].Count == 0 || !Can(u, w, use, tri, part, gone, g, P, uv, n, n2, move)) { look(u); continue; }
            var near = Around(use[u], tri, g, u);
            foreach (int t in use[u])
            {
                bool dies = false; for (int c = 0; c < 3; c++) dies |= g[tri[t * 3 + c]] == w;
                if (dies) { gone[t] = true; alive--; for (int c = 0; c < 3; c++) { int o = g[tri[t * 3 + c]]; if (o != u) use[o].Remove(t); } continue; }
                for (int c = 0; c < 3; c++) if (g[tri[t * 3 + c]] == u) tri[t * 3 + c] = move[tri[t * 3 + c]];
                use[w].Add(t);
            }
            use[u].Clear(); for (int i = 0; i < 10; i++) Q[w * 10 + i] += Q[u * 10 + i]; area[w] += area[u];
            foreach (int o in near) look(o);
        }
        var res = new List<int>[parts.Length]; for (int s = 0; s < res.Length; s++) res[s] = new List<int>();
        for (int t = 0; t < nt; t++) if (!gone[t]) for (int c = 0; c < 3; c++) res[part[t]].Add(tri[t * 3 + c]);
        var r = new int[res.Length][]; for (int s = 0; s < r.Length; s++) r[s] = res[s].ToArray(); return r;
    }

    static double Size(double[] lo, double[] hi, int i) { double x = hi[i * 3] - lo[i * 3], y = hi[i * 3 + 1] - lo[i * 3 + 1], z = hi[i * 3 + 2] - lo[i * 3 + 2]; return x * x + y * y + z * z; }

    static long Key(int a, int b) { return a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a; }

    static double Normal(double[] P, int a, int b, int c, double[] n)
    {
        double ux = P[b * 3] - P[a * 3], uy = P[b * 3 + 1] - P[a * 3 + 1], uz = P[b * 3 + 2] - P[a * 3 + 2], vx = P[c * 3] - P[a * 3], vy = P[c * 3 + 1] - P[a * 3 + 1], vz = P[c * 3 + 2] - P[a * 3 + 2];
        n[0] = uy * vz - uz * vy; n[1] = uz * vx - ux * vz; n[2] = ux * vy - uy * vx; double l = Math.Sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
        if (l > 1e-30) { n[0] /= l; n[1] /= l; n[2] /= l; } return l / 2;
    }

    static bool SameUv(float[] uv, int[] tri, int t, int v, int[] g, int group)
    {
        for (int c = 0; c < 3; c++) { int o = tri[t * 3 + c]; if (g[o] == group) return Math.Abs(uv[o * 2] - uv[v * 2]) < 1e-5 && Math.Abs(uv[o * 2 + 1] - uv[v * 2 + 1]) < 1e-5; }
        return false;
    }

    static double Bend(int[] b, float[] w, int x, int y)          // how differently two points follow the bones, 0 to 2
    {
        double d = 0;
        for (int i = 0; i < 4; i++) { double o = 0; for (int j = 0; j < 4; j++) if (b[y * 4 + j] == b[x * 4 + i]) o += w[y * 4 + j]; if (w[x * 4 + i] > 0) d += Math.Abs(w[x * 4 + i] - o); }
        for (int j = 0; j < 4; j++) { bool has = false; for (int i = 0; i < 4; i++) has |= w[x * 4 + i] > 0 && b[x * 4 + i] == b[y * 4 + j]; if (!has) d += w[y * 4 + j]; }
        return d;
    }

    static List<int> Around(List<int> ts, int[] tri, int[] g, int u)
    {
        var r = new List<int>(); foreach (int t in ts) for (int c = 0; c < 3; c++) { int o = g[tri[t * 3 + c]]; if (o != u && !r.Contains(o)) r.Add(o); } return r;
    }

    // may u be pulled onto w? move: which corner of w each corner of u becomes
    static bool Can(int u, int w, List<int>[] use, int[] tri, int[] part, bool[] gone, int[] g, double[] P, float[] uv, double[] n, double[] n2, Dictionary<int, int> move)
    {
        var map = move ?? new Dictionary<int, int>(); int shared = 0;
        foreach (int t in use[u])
        {
            int cu = -1, cw = -1; for (int c = 0; c < 3; c++) { int v = tri[t * 3 + c]; if (g[v] == u) cu = v; else if (g[v] == w) cw = v; }
            if (cw < 0) continue; shared++; int was; if (map.TryGetValue(cu, out was)) { if (was != cw && (Math.Abs(uv[was * 2] - uv[cw * 2]) > 1e-5 || Math.Abs(uv[was * 2 + 1] - uv[cw * 2 + 1]) > 1e-5)) return false; } else map[cu] = cw;
        }
        if (shared == 0 || shared > 2) return false;
        // the points both touch must be exactly the ones across the shared triangles, or a tunnel would close
        var a = Around(use[u], tri, g, u); int both = 0; foreach (int o in Around(use[w], tri, g, w)) if (a.Contains(o)) both++;
        if (both != shared) return false;
        // a point on an open edge may only slide along it
        foreach (int o in a) { int m = 0; foreach (int t in use[u]) for (int c = 0; c < 3; c++) if (g[tri[t * 3 + c]] == o) m++; if (m > 2) return false; if (m == 1 && shared != 1) return false; }
        foreach (int t in use[u])
        {
            int c0 = 0; bool dies = false; for (int c = 0; c < 3; c++) { int o = g[tri[t * 3 + c]]; if (o == u) c0 = c; if (o == w) dies = true; } if (dies) continue;
            int cu = tri[t * 3 + c0], v1 = tri[t * 3 + (c0 + 1) % 3], v2 = tri[t * 3 + (c0 + 2) % 3]; int cw;
            if (!map.TryGetValue(cu, out cw))
            {
                // a corner that isn't on the edge: fine if only its normal differs from one that is
                cw = -1; foreach (var kv in map) if (Math.Abs(uv[kv.Key * 2] - uv[cu * 2]) < 1e-5 && Math.Abs(uv[kv.Key * 2 + 1] - uv[cu * 2 + 1]) < 1e-5) { cw = kv.Value; break; }
                if (cw < 0) return false; map[cu] = cw;
            }
            double A = Normal(P, u, g[v1], g[v2], n), B = Normal(P, w, g[v1], g[v2], n2);
            if (B < 1e-13 || A > 1e-13 && n[0] * n2[0] + n[1] * n2[1] + n[2] * n2[2] < .35) return false;
            double l = Math.Max(Len(P, w, g[v1]), Math.Max(Len(P, w, g[v2]), Len(P, g[v1], g[v2]))); if (B * 2 / l < .02 && B / l < A / Math.Max(1e-20, Math.Max(Len(P, u, g[v1]), Math.Max(Len(P, u, g[v2]), Len(P, g[v1], g[v2]))))) return false;       // no new needles
            double ua = Turn(uv, cu, v1, v2), ub = Turn(uv, cw, v1, v2); if (Math.Abs(ua) > 1e-9 && ua * ub <= 0) return false;                 // the texture would fold over
        }
        return true;
    }

    // shading that no longer fits the surface: a hem's sideways normals pulled across the front of a jacket show as dark smears
    static double Smudge(int u, int w, List<int>[] use, int[] tri, int[] g, double[] P, float[] nm, double[] n, Dictionary<int, int> hop)
    {
        double sum = 0; var a = new int[3]; var b = new int[3];
        foreach (int t in use[u])
        {
            bool dies = false; for (int c = 0; c < 3; c++) { a[c] = tri[t * 3 + c]; b[c] = g[a[c]] == u ? hop[a[c]] : a[c]; dies |= g[a[c]] == w; } if (dies) continue;
            double A0 = Normal(P, g[a[0]], g[a[1]], g[a[2]], n), was = 0, now = 0; for (int c = 0; c < 3; c++) was += Math.Max(0, .9 - Dot(n, nm, a[c]));
            double A = Normal(P, g[b[0]], g[b[1]], g[b[2]], n); for (int c = 0; c < 3; c++) now += Math.Max(0, .9 - Dot(n, nm, b[c]));
            sum += Math.Max(0, now * A - was * A0) * A;
        }
        return sum;
    }
    static double Dot(double[] n, float[] nm, int v) { return n[0] * nm[v * 3] + n[1] * nm[v * 3 + 1] + n[2] * nm[v * 3 + 2]; }

    static double Len(double[] P, int a, int b) { double x = P[a * 3] - P[b * 3], y = P[a * 3 + 1] - P[b * 3 + 1], z = P[a * 3 + 2] - P[b * 3 + 2]; return x * x + y * y + z * z; }
    static double Turn(float[] uv, int a, int b, int c) { return ((double)uv[b * 2] - uv[a * 2]) * ((double)uv[c * 2 + 1] - uv[a * 2 + 1]) - ((double)uv[c * 2] - uv[a * 2]) * ((double)uv[b * 2 + 1] - uv[a * 2 + 1]); }

    struct Item { public double cost; public int u, w, stamp; }
    class Heap
    {
        readonly List<Item> h = new List<Item>(); public int Count { get { return h.Count; } }
        public void Push(double cost, int u, int w, int stamp)
        {
            h.Add(new Item { cost = cost, u = u, w = w, stamp = stamp }); int i = h.Count - 1;
            while (i > 0) { int q = (i - 1) / 2; if (h[q].cost <= h[i].cost) break; var t = h[q]; h[q] = h[i]; h[i] = t; i = q; }
        }
        public Item Pop()
        {
            var r = h[0]; h[0] = h[h.Count - 1]; h.RemoveAt(h.Count - 1); int i = 0;
            while (true) { int a = i * 2 + 1, b = a + 1, m = i; if (a < h.Count && h[a].cost < h[m].cost) m = a; if (b < h.Count && h[b].cost < h[m].cost) m = b; if (m == i) break; var t = h[m]; h[m] = h[i]; h[i] = t; i = m; }
            return r;
        }
    }
}
#endif
