import bpy,sys,os,time,traceback,importlib.util
R=r"D:\milos\TBRB\xbox_milo"; D=R+r"\_dbg_girl"
L=open(D+r"\bg_log.txt",'w',buffering=1)
def log(*a): L.write(' '.join(str(x) for x in a)+'\n')
try:
    import addon_utils
    addon_utils.enable('milotoolset-main')
    sp=importlib.util.spec_from_file_location('tbrb_clip_importer',D+r"\dev_importer.py"); m=importlib.util.module_from_spec(sp); sys.modules['tbrb_clip_importer']=m; sp.loader.exec_module(m); m.register()
    S=bpy.context.scene; sd=R+r"\songss\songs_dlc\norwhereman"
    A={}
    m.dress_sets(bpy.context,R,sd,'nowhereman',log)
    for n,a in A.items():
        fc={(f.data_path,f.array_index):f for f in m._act_fcurves(a.animation_data.action) if f.data_path in('location','rotation_euler')}
        big=[(f,round(fc['location',i].evaluate(f)-fc['location',i].evaluate(f-1),1)) for i in (0,1) for f in range(1592,2006) if abs(fc['location',i].evaluate(f)-fc['location',i].evaluate(f-1))>4]
        log('jumps',n,big,[round(fc['location',0].evaluate(f)) for f in range(1790,1829,6)])
    for o in S.objects:
        if o.type=='LIGHT' and 'hillside john' in o.name: log(o.name,[round(x,2) for x in -o.matrix_basis.to_3x3().col[2]])
    bpy.ops.wm.save_as_mainfile(filepath=D+r"\nowhereman_lit.blend")
    S.render.engine='BLENDER_EEVEE'; S.render.resolution_percentage=30; S.render.image_settings.file_format='JPEG'
    try: S.eevee.taa_render_samples=16
    except Exception as x: log(x)
    mk=sorted([x for x in S.timeline_markers if x.name.startswith('cut ')],key=lambda x:x.frame)
    [os.remove(D+"\\lit\\"+f) for f in os.listdir(D+r"\lit")]
    for i,f in ((15,0),(17,0),(19,0),(33,0),(7,0),(3,0),(1,0),(35,0),(20,0)):
        f=f or (mk[i-1].frame+mk[i].frame)//2; S.camera=mk[i-1].camera; S.frame_set(f)
        S.render.filepath=D+r"\lit\%02d_%d.jpg"%(i,f); bpy.ops.render.render(write_still=True)
except Exception: log(traceback.format_exc())
log('END')
