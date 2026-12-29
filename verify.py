"""Run from the extracted folder with Blender 5.3.0, no third-party add-ons."""
import bpy as b
import numpy as np
from pathlib import Path
import hashlib, sys
s=b.context.scene
O=s.objects
ctl=O['CTRL | Hall']
bench=O['BENCH | X']
def qa(*args):
    print("QA",*args,flush=True)
def close(a,v,tol=.0001):
    assert abs(a-v)<tol, (a,v)
def refresh():
    ctl.update_tag()
    b.context.view_layer.update()
    faulty=[o.name for o in O if o.animation_data and any(not d.driver.is_valid for d in o.animation_data.drivers)]
    assert not faulty,faulty
def points(o):
    if isinstance(o,str): o=O[o]
    obj=o.evaluated_get(b.context.evaluated_depsgraph_get())
    m=obj.data
    co=np.empty(len(m.vertices)*3,dtype='f')
    m.vertices.foreach_get("co",co)
    return co.reshape(-1,3)@np.array(obj.matrix_world)[:3,:3].T+np.array(obj.matrix_world)[:3,3]
def bounds(o):
    p=points(o)
    return p.min(axis=0),p.max(axis=0)
def spans(o,n):
    a=O[o].modifiers['Grid | 36 m']
    assert a.type=='ARRAY' and a.count==n,(o,a.count,n)
    rows=points(o)[:,1].reshape(n,-1)
    return (rows.min(axis=1)+rows.max(axis=1))/2
def inspect(label,n,x,gap):
    refresh()
    assert ctl['Bays']==n and not ctl['Cutaway'] and not ctl['Survey']
    close(bench.location.x,x)
    for row in 'ABC':
        centers=spans('Column '+row,n+1)
        assert np.allclose(centers,np.linspace(0,36,n+1),atol=.0001),centers
        assert np.allclose(spans('Base '+row,n+1),centers,atol=.0001)
    qa(label,'ABC columns/row',len(centers),'Y(m)',','.join('%g'%y for y in np.round(centers,4)))
    for side in ['-6','6']:
        assert np.allclose(spans('Truss '+side,n+1),centers,atol=.0001)
        for part in ('Purlin ','Roof '):
            obj=part+side
            assert np.allclose(spans(obj,n),(centers[1:]+centers[:-1])/2,atol=.0001)
            a,z=bounds(obj)
            close(a[1],0,.006)
            close(z[1],36,.006)
    walls=[bounds('End '+c) for c in 'NS']
    window=[bounds(k+t) for t in ('-12.32','12.32') for k in ('Ribbon ','Mullions ')]
    assert np.allclose(walls,refwall) and np.allclose(window,refwindow)
    cap=bounds('Eave caps and valley')
    for i in (0,2):
        close(window[i][1][2],8.83,.001)
        assert window[i+1][1][2]>=cap[0][2]
        assert window[i+1][0][0]>=cap[0][0] and window[i+1][1][0]<=cap[1][0]
    qa(label,'pitch %.3f m | roof panels/side %s | end walls & clerestories fixed | glazing head %.3f m'%(36/n,n,window[0][1][2]))
    guard=bounds('Guard WEST')[1][0]
    table=min(bounds(o)[0][0] for o in bench.children)
    close(guard,-6);close(table,x-.6);close(table-guard,gap)
    assert O['Table datum'].parent==bench
    qa(label,'guard %.3f m | bench edge %.3f m | clear %.0f mm'%(guard,table,(table-guard)*1000))
def render():
    s.render.resolution_percentage=25
    s.cycles.samples=4
    s.cycles.use_denoising=False
    s.cycles.use_adaptive_sampling=False
    s.render.use_persistent_data=False
    s.render.image_settings.file_format='PNG'
    s.render.filepath=str(Path.cwd()/'QA-view.png')
    b.ops.render.render(write_still=True)
    im=b.data.images.load(s.render.filepath,check_existing=False)
    p=np.asarray(im.pixels[:],dtype=np.float32)
    assert p.size==480*300*4 and p.reshape(-1,4)[:,:3].std()>.03
    b.data.images.remove(im)
    return p
assert b.app.version==(5,3,0)
assert Path(b.data.filepath).name=='Hall.blend' and s.camera.name=='01 Depth'
assert not b.data.libraries and not [p for p in b.utils.blend_paths() if p]
assert not b.data.actions and not b.data.armatures
qa("Blender",b.app.version_string,"objects",len(O),"materials",len(b.data.materials),"external paths 0 | libraries 0")
assert len([o for o in O if o.name.startswith("Motor ")])==14
assert len([o for o in O if o.name.startswith("Carrier ")])==14
refresh()
refwall=[bounds('End '+c) for c in 'NS']
refwindow=[bounds(k+t) for t in ('-12.32','12.32') for k in ('Ribbon ','Mullions ')]
inspect('DEFAULT',6,-3.3,2.1)
a=render()
ctl['Cutaway']=1
refresh()
assert O['Roof 6'].hide_render and O['End S'].hide_viewport and not O['Truss 6'].hide_render
ctl['Cutaway']=0
ctl['Bays']=8
bench.location.x=-3.6
inspect('EDIT',8,-3.6,1.8)
ctl['Survey']=1
refresh()
assert not O['Survey | edited state'].hide_render and O['Column A'].hide_render
qa('cutaway and edited survey visibility PASS')
ctl['Survey']=0
ctl['Bays']=6
bench.location.x=-3.3
inspect('RESET',6,-3.3,2.1)
assert O['Survey | edited state'].hide_render and not O['Roof 6'].hide_render
z=render()
diff=np.abs(z-a)
qa('01 Depth 480x300 4 spp | mean absolute RGBA difference %.8f | max %.8f'%(diff.mean(),diff.max()))
assert diff.mean()<.001
qa('PASS')
