// Mesh fur for Quest. On PC the game's fur is eight see-through layers, and Quest avatars can't have anything see-through. So on Quest thousands of
// little tufts grow out of the coat instead: each one is two triangles, lies the way the fur falls, and shows the piece of the coat it lies on.
// Vertex colours make the roots darker. Quest Version does it by itself for the rooftop coat and the Walrus, and TBRB > Mesh Fur does it to one that's
// already made (doing it again starts over from the smooth one)
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

public static class TBRBTufts
{
    class Style { public float many, length, width, ridge, lift, wild, root, middle; }      // many: per square metre. The rest in metres, and how dark the roots are
    static readonly Style Coat_ = new Style { many = 5250, length = .030f, width = .0108f, ridge = .002f, lift = .0062f, wild = .24f, root = .74f, middle = .92f };
    static readonly Style Shaggy = new Style { many = 3600, length = .046f, width = .0135f, ridge = .003f, lift = .0105f, wild = .3f, root = .5f, middle = .8f };
    static readonly Color32 Tuft = new Color32(255, 255, 255, 254);             // the see-through part isn't used on Quest: here it says "this is a tuft"

    static bool Coat(Renderer r) { return r.name.StartsWith("Outfit_rooftop") || r.name.StartsWith("Outfit_walrus01"); }
    // the PC material that this one was made from says whether it's fur. They have the same name
    static bool Furry(Material m)
    {
        if (!m || !m.HasProperty("_VertexColor")) return false; foreach (var who in new[] { "john", "paul", "george", "ringo" }) { var pc = AssetDatabase.LoadAssetAtPath<Material>(TBRBAvatarBuilder.Home + "/" + who + "/Materials/" + m.name + ".mat"); if (pc && pc.HasProperty("_Fur")) return pc.GetFloat("_Fur") > .5f; }
        return false;
    }

    // go: a Quest avatar. Returns what it did
    public static string On(GameObject go)
    {
        var said = new List<string>();
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(Coat))
        {
            bool fresh = true; for (int i = 0; r.sharedMesh && i < Mathf.Min(r.sharedMaterials.Length, r.sharedMesh.subMeshCount); i++)
            {
                var m = r.sharedMaterials[i]; if (!Furry(m)) continue; int before = r.sharedMesh.GetTriangles(i).Length / 3; int n = Grow(r.sharedMesh, i, fresh, r.name.Contains("walrus") ? Shaggy : Coat_, r.transform.InverseTransformDirection(go.transform.up).normalized, r.transform.InverseTransformDirection(go.transform.right).normalized); if (n == 0) continue; fresh = false;
                // the roots are darker now, so the rest is a bit brighter
                if (m.GetFloat("_VertexColor") < .5f) { var c = m.GetColor("_Color") * (r.name.Contains("walrus") ? 1.25f : 1.06f); c.a = 1; m.SetColor("_Color", c); m.SetFloat("_VertexColor", 1); EditorUtility.SetDirty(m); }
                EditorUtility.SetDirty(r.sharedMesh); said.Add(r.name.Substring(7) + ": " + n.ToString("N0") + " tufts, " + (r.sharedMesh.GetTriangles(i).Length / 3).ToString("N0") + " triangles (it was " + before.ToString("N0") + ")");
            }
        }
        return string.Join(", ", said);
    }

    // fresh: take off the tufts of the last time first. A costume can have two kinds of fur, and the second keeps the first's
    static int Grow(Mesh m, int sub, bool fresh, Style st, Vector3 up, Vector3 side)
    {
        float Length = st.length, Width = st.width, Ridge = st.ridge, Lift = st.lift, Wild = st.wild, Root = st.root, Middle = st.middle;
        // what it was before any tufts
        var P = m.vertices.ToList(); var N = m.normals.ToList(); var T = m.tangents.ToList(); var U = m.uv.ToList(); var C = m.colors32.ToList(); var B = m.boneWeights.ToList(); int nv = P.Count; if (N.Count != nv || U.Count != nv || B.Count != nv || m.blendShapeCount > 0) return 0;
        var tris = Enumerable.Range(0, m.subMeshCount).Select(i => m.GetTriangles(i).ToList()).ToArray();
        if (C.Count != nv) C = Enumerable.Repeat(new Color32(255, 255, 255, 255), nv).ToList();
        else if (fresh)
        {
            int first = C.FindIndex(c => c.a == Tuft.a); if (first >= 0) { for (int i = 0; i < tris.Length; i++) { var t = tris[i]; var keep = new List<int>(); for (int k = 0; k < t.Count; k += 3) if (t[k] < first) { keep.Add(t[k]); keep.Add(t[k + 1]); keep.Add(t[k + 2]); } tris[i] = keep; } int off = nv - first; P.RemoveRange(first, off); N.RemoveRange(first, off); U.RemoveRange(first, off); B.RemoveRange(first, off); C.RemoveRange(first, off); if (T.Count == nv) T.RemoveRange(first, off); nv = first; }
        }
        var coat = tris[sub]; int f = coat.Count / 3; if (f == 0) return 0; bool tan = T.Count == nv;

        // which triangles lie close to each one: the tufts take their colours from them
        var mid = new Vector3[f]; var size = new float[f]; var sum = new float[f]; float area = 0;
        for (int k = 0; k < f; k++) { Vector3 a = P[coat[k * 3]], b = P[coat[k * 3 + 1]], c = P[coat[k * 3 + 2]]; mid[k] = (a + b + c) / 3; size[k] = Mathf.Sqrt(Mathf.Max((a - mid[k]).sqrMagnitude, Mathf.Max((b - mid[k]).sqrMagnitude, (c - mid[k]).sqrMagnitude))); area += Vector3.Cross(b - a, c - a).magnitude / 2; sum[k] = area; }
        int Many = Mathf.RoundToInt(area * st.many); var near = new int[f][]; for (int k = 0; k < f; k++) near[k] = Enumerable.Range(0, f).Where(j => (mid[j] - mid[k]).magnitude < size[j] + size[k] + Length * 1.4f).ToArray();

        // spread evenly: a new one never lands close to another that faces the same way
        var rnd = new System.Random(3); Func<float> r01 = () => (float)rnd.NextDouble(); Func<float> bell = () => (r01() + r01() + r01() + r01() - 2) * 1.73f; float gap = Mathf.Sqrt(area / Many) * .72f; var grid = new Dictionary<Vector3Int, List<KeyValuePair<Vector3, Vector3>>>(); int made = 0;
        for (int tries = 0; tries < Many * 8 && made < Many; tries++)
        {
            int k = Array.BinarySearch(sum, r01() * area); if (k < 0) k = ~k; if (k >= f) continue; int ia = coat[k * 3], ib = coat[k * 3 + 1], ic = coat[k * 3 + 2]; float s1 = Mathf.Sqrt(r01()), s2 = r01(); var w = new Vector3(1 - s1, s1 * (1 - s2), s1 * s2);
            var p = P[ia] * w.x + P[ib] * w.y + P[ic] * w.z; var n = (N[ia] * w.x + N[ib] * w.y + N[ic] * w.z).normalized; if (n == Vector3.zero) continue; var cell = Vector3Int.FloorToInt(p / gap); bool free = true;
            for (int x = -1; x < 2 && free; x++) for (int y = -1; y < 2 && free; y++) for (int z = -1; z < 2 && free; z++) { List<KeyValuePair<Vector3, Vector3>> l; if (grid.TryGetValue(cell + new Vector3Int(x, y, z), out l)) foreach (var o in l) if ((o.Key - p).sqrMagnitude < gap * gap && Vector3.Dot(o.Value, n) > 0) { free = false; break; } }
            if (!free) continue; List<KeyValuePair<Vector3, Vector3>> mine; if (!grid.TryGetValue(cell, out mine)) grid[cell] = mine = new List<KeyValuePair<Vector3, Vector3>>(); mine.Add(new KeyValuePair<Vector3, Vector3>(p, n));

            // down on the body, towards the hand on the sleeves
            float x_ = Vector3.Dot(p, side), arm = Mathf.SmoothStep(0, 1, Mathf.InverseLerp(.17f, .27f, Mathf.Abs(x_))); var d = Vector3.Lerp(-up, side * Mathf.Sign(x_) - up * .5f, arm); d = (d - n * Vector3.Dot(d, n)); if (d.sqrMagnitude < 1e-6f) continue; d.Normalize();
            d = Quaternion.AngleAxis(bell() * Wild * Mathf.Rad2Deg, n) * d; var s = Vector3.Cross(n, d).normalized; float l_ = Length * Mathf.Lerp(.7f, 1.3f, r01()), wd = Width * Mathf.Lerp(.8f, 1.25f, r01()), h = Lift * Mathf.Lerp(.6f, 1.4f, r01()), hr = Ridge * Mathf.Lerp(.7f, 1.3f, r01());
            var q = new[] { p - s * wd / 2, p + s * wd / 2, p + d * l_ * .4f + n * (h * .5f + hr), p + d * l_ + n * h + s * l_ * bell() * .1f };
            var qn = new[] { n - s * .15f - d * .1f, n + s * .15f - d * .1f, n, n + d * .15f }; float tone = Mathf.Lerp(.93f, 1, r01()); var shade = new[] { Root, Root, Middle, 1f };
            var home = U[ia] * w.x + U[ib] * w.y + U[ic] * w.z; float dense = Mathf.Sqrt(Mathf.Abs((U[ib].x - U[ia].x) * (U[ic].y - U[ia].y) - (U[ib].y - U[ia].y) * (U[ic].x - U[ia].x)) / Mathf.Max(1e-9f, Vector3.Cross(P[ib] - P[ia], P[ic] - P[ia]).magnitude));
            var bone = Blend(B[ia], B[ib], B[ic], w); int at = P.Count;
            for (int j = 0; j < 4; j++)
            {
                var look = q[j] - n * (j > 1 ? h * .7f : 0); float best = 1e9f; var u = home;
                foreach (int o in near[k]) { if ((mid[o] - look).magnitude - size[o] > Mathf.Sqrt(best)) continue; Vector3 bw; float far = Closest(look, P[coat[o * 3]], P[coat[o * 3 + 1]], P[coat[o * 3 + 2]], out bw); if (far < best) { best = far; u = U[coat[o * 3]] * bw.x + U[coat[o * 3 + 1]] * bw.y + U[coat[o * 3 + 2]] * bw.z; } }
                if ((u - home).magnitude > dense * (q[j] - p).magnitude * 2.5f + 1e-5f) u = home;               // over a seam of the texture: that's another part of the coat
                P.Add(q[j]); N.Add(qn[j].normalized); U.Add(u); B.Add(bone); if (tan) T.Add(new Vector4(s.x, s.y, s.z, 1)); byte v = (byte)Mathf.RoundToInt(255 * shade[j] * tone); C.Add(new Color32(v, v, v, Tuft.a));
            }
            foreach (var t in new[] { new[] { 0, 2, 3 }, new[] { 2, 1, 3 } }) { bool flip = Vector3.Dot(Vector3.Cross(q[t[1]] - q[t[0]], q[t[2]] - q[t[0]]), n) < 0; coat.Add(at + t[0]); coat.Add(at + (flip ? t[2] : t[1])); coat.Add(at + (flip ? t[1] : t[2])); }
            made++;
        }
        for (int k = 0; k < f * 3; k++) { byte v = (byte)(255 * Mathf.Lerp(Root, 1, .4f)); C[coat[k]] = new Color32(v, v, v, 255); }

        // the winding of the coat itself says which side is out
        float turn = 0; for (int k = 0; k < f; k++) turn += Vector3.Dot(Vector3.Cross(P[coat[k * 3 + 1]] - P[coat[k * 3]], P[coat[k * 3 + 2]] - P[coat[k * 3]]), N[coat[k * 3]]); if (turn < 0) for (int k = f * 3; k < coat.Count; k += 3) { int x = coat[k + 1]; coat[k + 1] = coat[k + 2]; coat[k + 2] = x; }
        var bind = m.bindposes; var pack = MeshUtility.GetMeshCompression(m); m.Clear(); m.indexFormat = P.Count > 65535 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16; m.SetVertices(P); m.SetNormals(N); if (tan) m.SetTangents(T); m.SetUVs(0, U); m.SetColors(C); m.boneWeights = B.ToArray(); m.bindposes = bind;
        m.subMeshCount = tris.Length; for (int i = 0; i < tris.Length; i++) m.SetTriangles(tris[i], i); m.RecalculateBounds(); MeshUtility.SetMeshCompression(m, pack); return made;
    }

    // squared distance to a triangle, and where on it
    static float Closest(Vector3 p, Vector3 a, Vector3 b, Vector3 c, out Vector3 w)
    {
        Vector3 e = b - a, g = c - a, v = p - a; float d00 = Vector3.Dot(e, e), d01 = Vector3.Dot(e, g), d11 = Vector3.Dot(g, g), d20 = Vector3.Dot(v, e), d21 = Vector3.Dot(v, g), den = d00 * d11 - d01 * d01;
        if (den > 1e-14f) { float y = (d11 * d20 - d01 * d21) / den, z = (d00 * d21 - d01 * d20) / den; if (y >= 0 && z >= 0 && y + z <= 1) { w = new Vector3(1 - y - z, y, z); return (a + e * y + g * z - p).sqrMagnitude; } }
        float best = 1e9f; w = Vector3.right; var c3 = new[] { a, b, c };
        for (int i = 0; i < 3; i++) { Vector3 x = c3[i], y = c3[(i + 1) % 3] - x; float t = Mathf.Clamp01(Vector3.Dot(p - x, y) / Mathf.Max(1e-12f, y.sqrMagnitude)), far = (x + y * t - p).sqrMagnitude; if (far < best) { best = far; w = Vector3.zero; w[i] = 1 - t; w[(i + 1) % 3] = t; } }
        return best;
    }

    static BoneWeight Blend(BoneWeight a, BoneWeight b, BoneWeight c, Vector3 w)
    {
        var sum = new Dictionary<int, float>(); Action<int, float> add = (i, x) => { if (x <= 0) return; float y; sum.TryGetValue(i, out y); sum[i] = x + y; }; int k = 0;
        foreach (var x in new[] { a, b, c }) { float v = w[k++]; add(x.boneIndex0, x.weight0 * v); add(x.boneIndex1, x.weight1 * v); add(x.boneIndex2, x.weight2 * v); add(x.boneIndex3, x.weight3 * v); }
        var top = sum.OrderByDescending(x => x.Value).Take(4).ToList(); if (top.Count == 0) return a; float t = top.Sum(x => x.Value); while (top.Count < 4) top.Add(new KeyValuePair<int, float>(0, 0));
        return new BoneWeight { boneIndex0 = top[0].Key, weight0 = top[0].Value / t, boneIndex1 = top[1].Key, weight1 = top[1].Value / t, boneIndex2 = top[2].Key, weight2 = top[2].Value / t, boneIndex3 = top[3].Key, weight3 = top[3].Value / t };
    }

    // the coat on both, from the front and from close by: the PC one's fur on the left
    static void Picture(GameObject pc, GameObject quest, string outfit, string path)
    {
        const int S = 640; var all = new Texture2D(S * 2, S * 2, TextureFormat.RGB24, false); int col = 0;
        foreach (var who in new[] { pc, quest })
        {
            if (who)
            {
                var go = UnityEngine.Object.Instantiate(who); go.hideFlags = HideFlags.HideAndDontSave; go.SetActive(true); go.transform.position = new Vector3(0, -50, 0); var eye = new GameObject("Picture") { hideFlags = HideFlags.HideAndDontSave };
                try
                {
                    foreach (var r in go.GetComponentsInChildren<Renderer>(true)) { bool on = r.name == outfit || r.name == "Body"; if (r.name.StartsWith("Outfit_") || r.name.StartsWith("Hands_")) r.gameObject.SetActive(on); r.enabled = on; }
                    var c = eye.AddComponent<Camera>(); c.orthographic = true; c.clearFlags = CameraClearFlags.SolidColor; c.backgroundColor = new Color(.62f, .74f, .92f); c.nearClipPlane = .01f; c.farClipPlane = 12; var rt = new RenderTexture(S, S, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 }; c.targetTexture = rt; var f = go.transform; eye.transform.rotation = Quaternion.LookRotation(-f.forward);
                    for (int row = 0; row < 2; row++)
                    {
                        c.orthographicSize = row == 0 ? .5f : .17f; eye.transform.position = f.position + f.forward * 6 + Vector3.up * (row == 0 ? 1.13f : 1.05f) + f.right * (row == 0 ? 0 : .24f); c.Render();
                        RenderTexture.active = rt; all.ReadPixels(new Rect(0, 0, S, S), col * S, (1 - row) * S); RenderTexture.active = null;
                    }
                    c.targetTexture = null; rt.Release(); UnityEngine.Object.DestroyImmediate(rt);
                }
                finally { UnityEngine.Object.DestroyImmediate(eye); UnityEngine.Object.DestroyImmediate(go); }
            }
            col++;
        }
        all.Apply(); File.WriteAllBytes(Path.GetFullPath(path), all.EncodeToPNG()); UnityEngine.Object.DestroyImmediate(all); AssetDatabase.ImportAsset(path);
    }

    [MenuItem("TBRB/Mesh Fur")]
    static void Menu()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode) return; bool any = false; var roots = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects();
        foreach (var go in roots)
        {
            string pf = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(go), dir = pf == "" ? "" : Path.GetDirectoryName(pf).Replace('\\', '/'); if (!dir.StartsWith(TBRBAvatarBuilder.Home + "/Quest/")) continue;
            try
            {
                EditorUtility.DisplayProgressBar("Mesh fur", "Growing the fur on " + go.name, .5f); string said = On(go); if (said == "") continue; any = true; AssetDatabase.SaveAssets();
                int cut = go.name.IndexOf(" (Quest"); var pc = cut < 0 ? null : roots.FirstOrDefault(g => g.name == go.name.Substring(0, cut)); foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r => Coat(r) && r.sharedMaterials.Any(Furry))) Picture(pc, go, r.name, dir + "/Fur, " + r.name.Substring(7) + ".png"); Debug.Log("[TBRB] Mesh fur on " + go.name + ". " + said + ". There are pictures next to the PC one in " + dir);
            }
            catch (Exception e) { Debug.LogException(e); }
            finally { EditorUtility.ClearProgressBar(); }
        }
        if (!any) Debug.LogWarning("[TBRB] No Quest avatar in this scene has the rooftop coat or the Walrus with a fur material of its own. Make him with TBRB > Quest Version, PC Colors");
    }
}
#endif
