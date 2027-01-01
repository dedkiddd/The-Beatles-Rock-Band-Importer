// The Fox Theater's light looks. Every look of the game is a few rows of one small table: for each of the stage lights its colour and
// its aim, then for each lamp of the room its place, colour and direction. FoxShow mixes the rows that are on now into one row (Fox/Mix),
// and everything in the theatre reads that. In the editor nobody mixes, so the table's row _Row0 is used as it is.
#ifndef FOX_LOOK_INCLUDED
#define FOX_LOOK_INCLUDED
Texture2D_float _Now, _Table; float _Row0, _UdonFoxLive; float4 _UdonFoxHouse;      // house lights: x = how much brighter the room's own lamps are, y = light from all around, z = stage lights down
float4 FoxCell(int x) { return _UdonFoxLive > 0.5 ? _Now.Load(int3(x, 0, 0)) : _Table.Load(int3(x, (int)_Row0, 0)); }
float _Spots;      // how many stage lights a row starts with: 94 in the Fox Theater, 117 in Milton Keynes
#define FOX_SPOTS ((int)(_Spots + 0.5))
// P = place and range, C = colour and kind (0 and 2 a lamp, 1 the same way everywhere, 3 a spot on the floor), D = its way, and the spot's width at the end
void FoxLamp(int i, out float4 P, out float4 C, out float4 D) { int x = FOX_SPOTS * 2 + i * 3; P = FoxCell(x); C = FoxCell(x + 1); D = FoxCell(x + 2); }
float3 FoxTurn(float4 q, float3 v) { return v + 2 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
#endif
