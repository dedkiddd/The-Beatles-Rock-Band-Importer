import bpy,sys,os,traceback
from mathutils import Vector
R=r"D:\milos\TBRB\xbox_milo"; D=R+r"\_dbg_girl"
L=open(D+r"\bg_log.txt",'w',buffering=1)
def log(*a): L.write(' '.join(str(x) for x in a)+'\n')
try:
    S=bpy.context.scene; g=next(o for o in S.objects if o.type=='ARMATURE' and o.name.lower().startswith('george') and 'tbrb_home' in o)
    S.frame_set(200); c=g.matrix_world@g.pose.bones['bone_pelvis.mesh'].head; log('pelvis',[round(x,1) for x in c],'root',[round(x,1) for x in g.matrix_world.translation])
    near=[]
    dg=bpy.context.evaluated_depsgraph_get()
    for o in S.objects:
        if o.type=='MESH' and o.data.vertices and o.get('tbrb_set'):
            v=[o.matrix_world@Vector(b) for b in o.bound_box]; lo=[min(p[i] for p in v) for i in range(3)]; hi=[max(p[i] for p in v) for i in range(3)]
            d=max(max(lo[i]-c[i],c[i]-hi[i],0) for i in range(2))
            if d<45 and max(hi[i]-lo[i] for i in range(3))<140: near.append((round(d,1),o.name,o.get('tbrb_set'),o.hide_render,[round(x) for x in lo],[round(x) for x in hi]))
    for x in sorted(near)[:30]: log(x)
    for o in S.objects:
        if any(k in o.name.lower() for k in('stool','chair','bench','couch','amp')) and o.get('tbrb_set'): log('SEAT',o.name,o.type,o.hide_render,[round(x) for x in o.matrix_world.translation],o.parent.name if o.parent else None)
except Exception: log(traceback.format_exc())
log('END')
