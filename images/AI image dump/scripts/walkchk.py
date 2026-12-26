
import bpy,json,math
from mathutils import Vector
sc=bpy.context.scene; out={'cuts':[],'rig':[],'feet':{}}
mk=sorted([m for m in sc.timeline_markers if m.camera and m.name.startswith('cut ')],key=lambda m:m.frame)
out['cuts']=[(m.frame,m.name,m.camera.name,str(m.camera.get('tbrb_shot','')),str(m.camera.get('tbrb_env',''))) for m in mk]
rig=next(o for o in sc.objects if o.get('tbrb_camrig'))
out['lights']=[(o.name,o.parent.name if o.parent else None,[c.type for c in o.constraints]) for o in sc.objects if o.type=='LIGHT']
mem={}
for o in sc.objects:
    if o.type=='ARMATURE' and 'tbrb_player' not in o and ('tbrb_home' in o or 'tbrb_outfit' in o):
        for k in('john','paul','george','ringo'):
            if o.name.lower().startswith(k): mem.setdefault(k,o)
b0=next(iter(mem.values())); out['bones']=[b.name for b in b0.data.bones if any(x in b.name.lower() for x in('foot','toe','ankle','facing','pelvis'))]
def fr(a,b,st=1): return range(a,b,st)
for i,m in enumerate(mk):
    e=mk[i+1].frame if i+1<len(mk) else sc.frame_end
    r0=None; w=0; wf=0; cm=0;c0=None
    for f in range(m.frame,e,3):
        sc.frame_set(f)
        c=m.camera.matrix_world.to_quaternion(); d=c.inverted()@rig.matrix_world.to_quaternion()
        if r0 is None: r0=d;c0=c
        x=math.degrees(r0.rotation_difference(d).angle); x=min(x,360-x)
        y=math.degrees(c0.rotation_difference(c).angle); cm=max(cm,min(y,360-y))
        if x>w: w=x;wf=f
    out['rig'].append((m.frame,e,round(w,2),wf,round(cm,1)))
want=[x for x in out['bones'] if 'foot' in x.lower() or 'toe' in x.lower() or 'ankle' in x.lower() or 'pelvis' in x.lower()]
for k,o in mem.items():
    L=[]
    for f in range(1580,2010):
        sc.frame_set(f)
        L.append([f]+[[round(v,2) for v in (o.matrix_world@o.pose.bones[n].head)] for n in want]+[[round(o.location.x,2),round(o.location.y,2),round(o.rotation_euler.z,3)]])
    out['feet'][k]=L
out['want']=want; out['fps']=sc.render.fps/sc.render.fps_base
json.dump(out,open(r"D:\milos\TBRB\xbox_milo\_dbg_girl\walk.json",'w'))
print('WALKDONE')
