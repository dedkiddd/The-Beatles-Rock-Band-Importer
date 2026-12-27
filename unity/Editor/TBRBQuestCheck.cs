// TBRB > Check Shaders for Quest: compiles every TBRB shader the way a Quest upload does and says which ones can't work there.
// Nothing in the project is changed, and you don't have to switch Unity to Android first.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;

public static class TBRBQuestCheck
{
    // Quest reads a texture roughly unless the shader asks for all of it. Fine for pictures, but places come out centimetres off and shake
    static void Precise(string glsl, HashSet<string> numbers, List<string> wrong)
    {
        foreach (var n in numbers) if (System.Text.RegularExpressions.Regex.IsMatch(glsl, @"(lowp|mediump)\s+sampler2D\s+" + n + @"\b")) wrong.Add(n + " holds numbers, but Quest reads it roughly: declare it sampler2D_float (or Texture2D_float)");
    }

    // Unity's compiler can forget to fetch which eye it's drawing, and then uses whatever was in that slot, like the pixel's colour: TV static
    static void Eyes(string glsl, List<string> wrong)
    {
        if (glsl.Contains("[floatBitsToInt(") && System.Text.RegularExpressions.Regex.IsMatch(glsl, @"unity_Stereo\w+\[floatBitsToInt\(") && !glsl.Contains("uintBitsToFloat(vs_BLENDINDICES0")) wrong.Add("looks up the wrong eye on Quest (TV static): work out _WorldSpaceCameraPos in vert and pass it on, don't ask for it in frag");
    }

    // for looking into something that only goes wrong on Quest: the very code the headset gets, in Unity's Editor.log
    [MenuItem("TBRB/Write Quest Shader Code to the Log")]
    static void Write()
    {
        foreach (var x in new[] { new[] { "TBRB/Set", "_AIR _LIT" }, new[] { "TBRB/Beam", "" }, new[] { "TBRB/People", "_AIR _CARD" } })
        {
            var sh = Shader.Find(x[0]); if (!sh) continue; var pass = ShaderUtil.GetShaderData(sh).GetSubshader(0).GetPass(0);
            var r = pass.CompileVariant(ShaderType.Vertex, x[1].Split(' ').Where(k => k != "").Concat(new[] { "STEREO_MULTIVIEW_ON" }).ToArray(), ShaderCompilerPlatform.GLES3x, BuildTarget.Android);
            Console.WriteLine("[TBRB] QUEST CODE " + x[0] + " " + x[1] + "\n" + Encoding.ASCII.GetString(r.ShaderData) + "\n[TBRB] END");
        }
        Debug.Log("[TBRB] Quest shader code is in the Editor log");
    }

    [MenuItem("TBRB/Check Shaders for Quest")]
    public static void Run()
    {
        var said = new StringBuilder(); int bad = 0, good = 0;
        var every = AssetDatabase.FindAssets("t:Material").Select(AssetDatabase.GUIDToAssetPath).Where(p => p.Contains("TBRB")).Select(AssetDatabase.LoadAssetAtPath<Material>).Where(m => m && m.shader).ToArray();
        var used = every.GroupBy(m => m.shader).ToDictionary(g => g.Key, g => g.Select(m => m.shaderKeywords).ToArray());
        foreach (var path in AssetDatabase.FindAssets("TBRB t:Shader").Select(AssetDatabase.GUIDToAssetPath).Distinct().OrderBy(p => p))
        {
            var sh = AssetDatabase.LoadAssetAtPath<Shader>(path); if (!sh || !sh.name.StartsWith("TBRB/")) continue;
            var sets = new List<string[]> { new string[0] }; string[][] mats; if (used.TryGetValue(sh, out mats)) sets.AddRange(mats); sets = sets.GroupBy(k => string.Join(" ", k.OrderBy(x => x))).Select(g => g.First()).ToList();
            // textures that hold places and movement, not pictures
            var numbers = new HashSet<string>(); foreach (var m in every.Where(m => m.shader == sh)) foreach (var n in m.GetTexturePropertyNames()) { var t = m.GetTexture(n) as Texture2D; if (t && (t.format == TextureFormat.RGBAFloat || t.format == TextureFormat.RFloat || t.format == TextureFormat.RGFloat)) numbers.Add(n); }
            var wrong = new List<string>(); var data = ShaderUtil.GetShaderData(sh); string text = File.ReadAllText(Path.GetFullPath(path));
            foreach (var line in text.Split('\n').Where(l => l.TrimStart().StartsWith("#pragma only_renderers") && !l.Contains("vulkan"))) wrong.Add("is only made for PC, so on Quest nothing of it is drawn: " + line.Trim());
            if (text.Contains("GrabPass")) wrong.Add("copies the screen (GrabPass), which breaks on Quest: it has to stay switched off there");
            foreach (var api in new[] { ShaderCompilerPlatform.Vulkan, ShaderCompilerPlatform.GLES3x })
                foreach (var keys in sets)
                    foreach (var stage in new[] { ShaderType.Vertex, ShaderType.Fragment })
                        for (int s = 0; s < data.SubshaderCount; s++) for (int p = 0; p < data.GetSubshader(s).PassCount; p++)
                        {
                            var pass = data.GetSubshader(s).GetPass(p); if (!pass.HasShaderStage(stage)) continue; string what = api + " " + stage + " [" + string.Join(" ", keys) + "]: ";
                            try { var r = pass.CompileVariant(stage, keys.Concat(new[] { "STEREO_MULTIVIEW_ON" }).ToArray(), api, BuildTarget.Android); if (r.Success && api == ShaderCompilerPlatform.GLES3x) { string glsl = Encoding.ASCII.GetString(r.ShaderData); Precise(glsl, numbers, wrong); Eyes(glsl, wrong); }
                                if (!r.Success) wrong.Add(what + (r.Messages.Length == 0 ? "not made for this" : string.Join("; ", r.Messages.Select(m => m.message + " (line " + m.line + ")").Take(3)))); }
                            catch (Exception e) { wrong.Add(what + e.Message); }
                        }
            if (wrong.Count == 0) { good++; said.AppendLine("OK    " + sh.name + "  (" + sets.Count + " kinds)"); } else { bad++; said.AppendLine("BAD   " + sh.name); foreach (var w in wrong.Distinct().Take(8)) said.AppendLine("        " + w); }
        }
        string all = "Shaders on Quest: " + good + " fine, " + bad + " not\n" + said; if (bad > 0) Debug.LogWarning("[TBRB] " + all); else Debug.Log("[TBRB] " + all);
    }
}
#endif
