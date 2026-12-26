import bpy,sys,os,time,traceback,importlib.util,math,json
R=r"D:\milos\TBRB\xbox_milo"; D=R+r"\_dbg_girl"
L=open(D+r"\bg_log.txt",'w',buffering=1)
def log(*a): L.write(' '.join(str(x) for x in a)+'\n')
try:
    import addon_utils
    addon_utils.enable('milotoolset-main')
    for k in [k for k in sys.modules if k.startswith('tbrb_clip_importer')]:
        try: sys.modules[k].unregister()
        except Exception: pass
        del sys.modules[k]
    sp=importlib.util.spec_from_file_location('tbrb_clip_importer',D+r"\dev_importer.py"); m=importlib.util.module_from_spec(sp); sys.modules['tbrb_clip_importer']=m; sp.loader.exec_module(m); m.register()
    for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
    S=bpy.context.scene; S.render.fps=30; S.render.resolution_x=1920; S.render.resolution_y=1080
    t=time.time()
    log(bpy.ops.import_anim.tbrb_band(filepath=R+r"\songss\songs_dlc\norwhereman\nowhereman.mid",camera_shots=True)); log('band',round(time.time()-t),len(S.objects))
    bpy.ops.wm.save_as_mainfile(filepath=D+r"\nowhereman_v220.blend")
    mk=sorted([x for x in S.timeline_markers if x.name.startswith('cut ')],key=lambda x:x.frame)
    log('cull off:',sorted({s.material.name for o in S.objects if o.type=='MESH' for s in o.material_slots if s.material and not s.material.use_backface_culling})[:60])
    from mathutils import Vector
    for k,o in m._cam_members(S).items():
        L_=[]
        for f in (20,200,390,403,406,500,1200,1620):
            S.frame_set(f); pb=o.pose.bones; w=lambda n:(o.matrix_world@pb[n].head)
            L_.append((f,round(w('bone_pelvis.mesh').z-o.matrix_world.translation.z,1),round(min(w('bone_L-ankle.mesh').z,w('bone_R-ankle.mesh').z)-o.matrix_world.translation.z,1)))
        log('HIPS',k,L_)
    S.render.engine='BLENDER_EEVEE'; S.render.resolution_percentage=30; S.render.image_settings.file_format='JPEG'
    try: S.eevee.taa_render_samples=16
    except Exception as x: log(x)
    os.makedirs(D+r"\lit",exist_ok=True); [os.remove(D+"\\lit\\"+f) for f in os.listdir(D+r"\lit")]
    for f in (48,221,412,500,615,1140,1620,3420,4410):
        i=max(k for k,x in enumerate(mk) if x.frame<=f); S.camera=mk[i].camera; S.frame_set(f)
        S.render.filepath=D+r"\lit\%04d.jpg"%f; bpy.ops.render.render(write_still=True)
    for o in S.objects:
        if o.get('tbrb_seat'): log('CHAIR',o.name,o.parent.name,[round(x,1) for x in o.matrix_world.translation],[(int(k.co[0]),k.co[1]) for fc in m._act_fcurves(o.animation_data.action) for k in fc.keyframe_points])
    bpy.ops.wm.save_as_mainfile(filepath=D+r"\nowhereman_v220.blend")
    for x in list(S.timeline_markers): x.camera=None
    g=m._cam_members(S)['george']; cd=bpy.data.cameras.new('look'); co=bpy.data.objects.new('look',cd); S.collection.objects.link(co); cd.lens=32; cd.clip_end=5000
    S.camera=co
    for f in (60,300):
        S.frame_set(f); c=g.matrix_world@g.pose.bones['bone_pelvis.mesh'].head; a=g.matrix_world.to_3x3()@Vector((0.55,1,0)); a.normalize()
        for q,d in (('a',a),('b',Vector((a.y,-a.x,0)))):
            co.location=c+d*85+Vector((0,0,22)); co.rotation_euler=(c+Vector((0,0,4))-co.location).to_track_quat('-Z','Y').to_euler()
            S.render.filepath=D+r"\lit\george_%d%s.jpg"%(f,q); bpy.ops.render.render(write_still=True)
    import zipfile
    with zipfile.ZipFile(D+r"\cams.zip",'w') as z:
        for f in os.listdir(D+r"\lit"): z.write(D+"\\lit\\"+f,f)
except Exception: log(traceback.format_exc())
log('END')
