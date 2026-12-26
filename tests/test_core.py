import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shot_wizard_core as c
said=[]
def mk(win=(100,100,400,300)):
    r=c.Rect(*win,1920,1080)
    return c.Session(r,win,said.append,"ar",10), r
def test():
    s,r=mk()
    s.handle("Right"); assert r.tup()==(110,100,400,300)
    s.handle("Down"); assert r.y==110
    s.handle("Left",shift=True); assert (r.x,r.w)==(100,410)
    s.handle("Up",shift=True); assert (r.y,r.h)==(100,310)
    s.handle("Right",ctrl=True); assert r.right==520
    s.handle("Down",ctrl=True); assert r.bottom==420
    s.handle("Up",ctrl=True,shift=True); assert r.tup()==(90,90,440,340)
    s.handle("Down",ctrl=True,shift=True); assert r.tup()==(100,100,420,320)
    s.handle("Page_Up"); assert s.step==50
    s.handle("Page_Up"); assert s.step==50
    s.handle("Page_Down"); s.handle("Page_Down"); assert s.step==1
    s.handle("Right"); assert r.x==101
    s.handle("s"); assert r.tup()==(0,0,1920,1080)
    s.handle("w"); assert r.tup()==(100,100,400,300)
    # clamps
    s.handle("s"); said.clear(); s.handle("Right"); assert said[-1]==c.phrase("ar","blocked")
    r.x,r.y,r.w,r.h=1900,0,20,20
    assert not r.move_right_edge(5)
    r.x,r.y,r.w,r.h=0,0,15,15
    assert not r.move_left_edge(10)
    # info
    s2,r2=mk((0,0,960,540)); assert r2.percent()==25
    assert "960" in s2.info(2) and "540" in s2.info(2)
    assert "0" in s2.info(1)
    assert r2.exceeds((0,0,960,540)) is False
    r2.w=1000; assert r2.exceeds((0,0,960,540)) is True
    assert s2.info(6)==c.phrase("ar","window_outside")
    r2.x=-5; assert r2.off_screen() and s2.info(5)==c.phrase("ar","offscreen_yes")
    assert s2.info(7)==c.phrase("ar","step",n=10)
    s3=c.Session(c.Rect(0,0,100,100,1920,1080),None,said.append,"ar")
    assert s3.info(6)==c.phrase("ar","window_unknown")
    said.clear(); s2.handle("space"); assert len(said)==1 and said[0].count("،")>=3
    # save/copy/cancel
    calls=[]
    s4=c.Session(c.Rect(0,0,100,100,1920,1080),None,said.append,"ar",save_fn=lambda r:("a.png","/x"),copy_fn=lambda r:calls.append(1),close=lambda:calls.append("close"))
    s4.handle("Return"); assert s4.done and "a.png" in said[-1] and calls==["close"]
    s5=c.Session(c.Rect(0,0,100,100,1920,1080),None,said.append,"en",copy_fn=lambda r:calls.append("copy"),close=lambda:None)
    s5.handle("c"); assert said[-1]=="Copied to the clipboard"
    s6=c.Session(c.Rect(0,0,100,100,1920,1080),None,said.append,"ar",close=lambda:None); s6.handle("Escape"); assert said[-1]=="تم الإلغاء"
    s7=c.Session(c.Rect(0,0,100,100,1920,1080),None,said.append,"ar",save_fn=lambda r:1/0,close=lambda:None); s7.handle("Return"); assert "فشل" in said[-1]
    assert c.interpret_key("x",False,False)==("ignore",)
    # every key 1-7 maps
    for i in "1234567": assert c.interpret_key(i,False,False)==("info",int(i))
    # config roundtrip
    d=tempfile.mkdtemp(); p=os.path.join(d,"a/c.json")
    cfg=c.load_config(p); assert cfg["language"]=="ar"
    cfg["language"]="en"; cfg["step"]=50; c.save_config(cfg,p); assert c.load_config(p)["step"]==50
    open(p,"w").write("garbage"); assert c.load_config(p)["language"]=="ar"
    # unique path
    f=os.path.join(d,"shots"); p1=c.unique_path(f,"s.png"); open(p1,"w").close(); p2=c.unique_path(f,"s.png"); assert p1!=p2
    # all Arabic phrases have English counterpart and format ok
    assert set(c.PHRASES["ar"])==set(c.PHRASES["en"])
    print("core tests pass")
test()
