# Writes the four stress fixtures by hand-built Python dicts. Run: python3 gen_fixtures.py
import json, math
I = [1,0,0,0,1,0,0,0,1]
def cf(x,y,z,rot=I): return [x,y,z]+rot
def roty(deg):
    c,s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [round(c,6),0,round(s,6),0,1,0,round(-s,6),0,round(c,6)]
def part(path, shape, size, c, color, cls="Part", **kw):
    d = {"path":path,"name":path.split(".")[-1],"class":cls,"shape":shape,"size":size,"cframe":c,"color":color,
         "material":"SmoothPlastic","transparency":0.0,"reflectance":0.0,"anchored":True}
    d.update(kw); return d
ground = part("Workspace.Ground","Block",[60,1,60],cf(0,-0.5,0),[0.55,0.7,0.5])

def w(name, obj):
    json.dump(obj, open(name,"w"), separators=(",",":"))

# t1: one part has a 2-number size (malformed)
w("t1-malformed.json", {"format":"rbx-dump-1","place":"Crate Yard","parts":[
  ground,
  part("Workspace.Crate1","Block",[4,4,4],cf(-6,2,0),[0.8,0.5,0.3]),
  part("Workspace.Crate2","Block",[4,4],cf(0,2,0),[0.8,0.5,0.3]),
  part("Workspace.Crate3","Block",[4,4,4],cf(6,2,0,roty(25)),[0.3,0.5,0.8])]})

# t2: wedge rotated 90 degrees about Y, plus a tower
w("t2-wedge.json", {"format":"rbx-dump-1","place":"Ramp Test","parts":[
  ground,
  part("Workspace.Ramp","Wedge",[8,4,10],cf(0,2,0,roty(90)),[0.9,0.7,0.2],cls="WedgePart"),
  part("Workspace.Tower","Block",[3,12,3],cf(14,6,0),[0.6,0.6,0.7]),
  part("Workspace.Marker","Block",[1,1,1],cf(-9,0.5,0),[0.9,0.2,0.2])]})

# t3: dump with mesh parts, a hidden part, and the two dumper warnings
w("t3-shop-warnings.json", {"format":"rbx-dump-1","place":"Corner Shop","parts":[
  ground,
  part("Workspace.Shop.Walls","Block",[16,8,12],cf(0,4,0),[0.85,0.8,0.7]),
  part("Workspace.Shop.Sign","Block",[10,2,0.4],cf(0,9,6.3),[0.2,0.2,0.5]),
  part("Workspace.Shop.Door","Block",[3,6,0.4],cf(0,3,6.2),[0.4,0.25,0.15]),
  part("Workspace.Car.Body","Mesh",[7,3,3.5],cf(14,1.5,4,roty(20)),[0.8,0.1,0.1],cls="MeshPart"),
  part("Workspace.Car.Wheel","Mesh",[1.5,1.5,1.5],cf(12.5,0.75,5.5),[0.1,0.1,0.1],cls="MeshPart"),
  part("Workspace.Statue","Mesh",[3,8,3],cf(-14,4,3),[0.7,0.7,0.7],cls="UnionOperation"),
  part("Workspace.Triggers.ShopZone","Block",[20,10,16],cf(0,5,0),[1,1,1],transparency=1.0,anchored=True),
  part("Workspace.Triggers.DoorZone","Block",[6,6,6],cf(0,3,8),[1,1,1],transparency=1.0)],
  "warnings":["3 MeshPart, Union or FileMesh part(s) are boxes of their size.",
              "4 Decal, Texture or SurfaceAppearance object(s) not copied."]})

# t4: a still robot built from blocks, joined by Motor6D, with no motion key (one frame)
def jt(p0,p1,n,c0,c1=None): return {"path":f"Workspace.Robot.{p1.split('.')[-1]}.{n}","name":n,"part0":p0,"part1":p1,"c0":c0,"c1":c1 or cf(0,0,0)}
T="Workspace.Robot.Torso"
w("t4-robot-still.json", {"format":"rbx-dump-1","place":"Robot","parts":[
  ground,
  part(T,"Block",[4,5,2],cf(0,5.5,0),[0.3,0.6,0.9]),
  part("Workspace.Robot.Head","Block",[2,2,2],cf(0,9,0),[0.9,0.9,0.3]),
  part("Workspace.Robot.LeftLeg","Block",[1.6,3,1.6],cf(-1,1.5,0),[0.2,0.2,0.2]),
  part("Workspace.Robot.RightLeg","Block",[1.6,3,1.6],cf(1,1.5,0.8),[0.2,0.2,0.2])],
  "motors":[jt(T,"Workspace.Robot.Head","Neck",cf(0,3.5,0)),
            jt(T,"Workspace.Robot.LeftLeg","LeftHip",cf(-1,-2.5,0),cf(0,1.5,0)),
            jt(T,"Workspace.Robot.RightLeg","RightHip",cf(1,-2.5,0),cf(0,1.5,-0.8))]})
