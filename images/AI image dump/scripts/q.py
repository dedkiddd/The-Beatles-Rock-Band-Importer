
import bpy,traceback
D=r"D:\milos\TBRB\xbox_milo\_dbg_girl"
L=open(D+r"\q.txt",'w',buffering=1)
try:
    S=bpy.context.scene; r=S.render; r.engine='BLENDER_EEVEE'; r.resolution_percentage=30; r.image_settings.file_format='JPEG'
    mk=sorted([x for x in S.timeline_markers if x.name.startswith('cut ')],key=lambda x:x.frame)
    S.camera=mk[16].camera; S.frame_set(1474)
    li=[o for o in S.objects if o.type=='LIGHT' and not o.hide_render]
    for o in li: print(o.name,[round(x,2) for x in -o.matrix_world.to_3x3().col[2]],o.light_linking.receiver_collection and (o.light_linking.receiver_collection.name,len(o.light_linking.receiver_collection.all_objects)),o.data.energy,[round(x,2) for x in o.data.color],file=L)
    cam=S.camera.matrix_world.to_3x3(); print('cam right',[round(x,2) for x in cam.col[0]],'fwd',[round(-x,2) for x in cam.col[2]],file=L)
    rig=[o for o in S.objects if o.get('tbrb_camrig')]; print('rigs',[(o.name,[round(x,2) for x in o.matrix_world.to_3x3().col[1]]) for o in rig],file=L)
    j=S.objects['john_skeleton']; ms=[o for o in j.users_collection[0].all_objects if o.type=='MESH' and 'head' in o.name and not o.hide_render]
    for o in ms[:3]:
        m=o.material_slots[0].material; print(o.name,m.name,m.surface_render_method,[n.type for n in m.node_tree.nodes][:8],file=L)
        g=[n for n in m.node_tree.nodes if n.type=='GROUP'][0].node_tree; print([(n.type,n.name,getattr(n,'operation','')) for n in g.nodes],file=L)
    def sh(n):
        r.filepath=D+r"\lit\%s.jpg"%n; bpy.ops.render.render(write_still=True)
    w=S.world.node_tree.nodes['tbrb_ambient'].inputs[1]
    sh('a_all')
    for o in li:
        if 'char_left' not in o.name: o.data.energy=0
    w.default_value=0; sh('b_warm')
    for o in li:
        if 'char_left' in o.name: o.light_linking.receiver_collection=None
    sh('c_nolink')
    for o in li: o.data.energy=0
    w.default_value=1; sh('d_ambient')
except Exception: print(traceback.format_exc(),file=L)
