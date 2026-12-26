import bpy,sys,os,time,traceback,importlib.util
R=r"D:\milos\TBRB\xbox_milo"; D=R+r"\_dbg_girl"
L=open(D+r"\bg_log.txt",'w',buffering=1)
def log(*a): L.write(' '.join(str(x) for x in a)+'\n')
try:
    import addon_utils
    addon_utils.enable('milotoolset-main')
    sp=importlib.util.spec_from_file_location('tbrb_clip_importer',D+r"\dev_importer.py"); m=importlib.util.module_from_spec(sp); sys.modules['tbrb_clip_importer']=m; sp.loader.exec_module(m); m.register()
    S=bpy.context.scene; sd=R+r"\songss\songs_dlc\norwhereman"
    fx,_=m.post_effects(R); log('effects read',len(fx))
    t=time.time(); m.import_post_effects(bpy.context,R,sd,'nowhereman',log); log('built',round(time.time()-t,1))
    S.render.engine='BLENDER_EEVEE'; S.render.resolution_percentage=30; S.render.image_settings.file_format='JPEG'
    S.eevee.taa_render_samples=16
    mk=sorted([x for x in S.timeline_markers if x.name.startswith('cut ')],key=lambda x:x.frame)
    os.makedirs(D+r"\lit",exist_ok=True); [os.remove(D+"\\lit\\"+f) for f in os.listdir(D+r"\lit")]
    bpy.ops.wm.save_as_mainfile(filepath=D+r"\nowhereman_v221.blend")
    for f,v in ((600,0.0),(1006,0.0),(1030,0.0),(3390,0.0),(4640,0.0),(4640,1.0)):
        bpy.data.node_groups['TBRB post effects'].nodes['PS3 POSTERIZE'].outputs[0].default_value=v
        i=max(k for k,x in enumerate(mk) if x.frame<=f); S.camera=mk[i].camera; S.frame_set(f)
        S.render.resolution_percentage=67; S.render.filepath=D+r"\lit\%04d_p%d.jpg"%(f,v); bpy.ops.render.render(write_still=True)
    log('dial saved',bpy.data.node_groups['TBRB post effects'].nodes['PS3 POSTERIZE'].outputs[0].default_value)
    import zipfile
    with zipfile.ZipFile(D+r"\cams.zip",'w') as z:
        for f in os.listdir(D+r"\lit"): z.write(D+"\\lit\\"+f,f)
except Exception: log(traceback.format_exc())
log('END')
