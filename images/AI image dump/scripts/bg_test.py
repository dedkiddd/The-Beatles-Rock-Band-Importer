import bpy,sys,os,time,traceback,importlib.util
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
    S=bpy.context.scene
    with bpy.data.libraries.load(D+r"\nowhereman_with_cameras_rescue.blend") as (a,b): b.collections=['nowhereman band']
    S.collection.children.link(b.collections[0]); S.frame_start=1; S.frame_end=4919; S.render.fps=30
    S.render.resolution_x=1920; S.render.resolution_y=1080
    t=time.time(); sd=R+r"\songss\songs_dlc\norwhereman"
    m.import_camera_shots(bpy.context,R,sd,'nowhereman',1,log); log('cams',round(time.time()-t))
    t=time.time(); m.dress_sets(bpy.context,R,sd,'nowhereman',log); log('dress',round(time.time()-t))
    for n in('hill_main.mesh','bush_a01.mesh','studio_floor.1.mesh','sky_box.mesh'):
        o=S.objects.get(n)
        if o: log(n,[(x.name,x.domain) for x in o.data.color_attributes],[u.name for u in o.data.uv_layers],o.material_slots[0].material.name)
    bpy.ops.wm.save_as_mainfile(filepath=D+r"\nowhereman_lit.blend")
    S.render.engine='BLENDER_EEVEE'; S.render.resolution_percentage=30; S.render.image_settings.file_format='JPEG'
    try: S.eevee.taa_render_samples=16
    except Exception as x: log(x)
    mk=sorted([x for x in S.timeline_markers if x.name.startswith('cut ')],key=lambda x:x.frame)
    os.makedirs(D+r"\lit",exist_ok=True); [os.remove(D+"\\lit\\"+f) for f in os.listdir(D+r"\lit")]
    for i in (3,2,14,15,21,31,35,42,33):
        e=mk[i].frame if i<len(mk) else 4910; S.camera=mk[i-1].camera; S.frame_set((mk[i-1].frame+e)//2)
        S.render.filepath=D+r"\lit\%02d.jpg"%i; t=time.time(); bpy.ops.render.render(write_still=True); log('render',i,round(time.time()-t,1))
except Exception: log(traceback.format_exc())
log('END')
