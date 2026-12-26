import os, sys, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gi
gi.require_version("Gtk","3.0"); gi.require_version("Gdk","3.0")
from gi.repository import Gtk, Gdk, GLib
import shot_wizard_core as core, shot_wizard_gtk as g
import tempfile
out=tempfile.mkdtemp()
# fake app window: left half red, right half blue, at 100,100 size 400x300
w=Gtk.Window(); w.move(100,100); w.set_default_size(400,300); w.set_decorated(False)
da=Gtk.DrawingArea()
def d(wd,cr):
    cr.set_source_rgb(1,0,0); cr.rectangle(0,0,200,300); cr.fill()
    cr.set_source_rgb(0,0,1); cr.rectangle(200,0,200,300); cr.fill()
da.connect("draw",d); w.add(da); w.show_all(); g.pump(300)
sw,sh=g.screen_size(); print("screen",sw,sh)
said=[]
rect=core.Rect(100,100,400,300,sw,sh)
state={}
def save(r):
    pb=g.capture_pixbuf(*r.tup()); p=g.save_png(pb,out); return os.path.basename(p),out
def copy(r):
    g.copy_to_clipboard(g.capture_pixbuf(*r.tup()))
def close():
    state["ov"].close_overlay()
sess=core.Session(rect,(100,100,400,300),said.append,"ar",10,save_fn=save,copy_fn=copy,close=close)
ov=g.Overlay(rect,sess.handle); sess.redraw=ov.redraw; state["ov"]=ov
print("grab ok:",ov.open())
def keys(*ks):
    subprocess.run(["xdotool","key",*ks])
def seq():
    keys("Right","Right"); g.pump(100)
    keys("ctrl+shift+Up"); g.pump(100)
    keys("1"); keys("2"); keys("7"); keys("4"); keys("5"); keys("6"); g.pump(100)
    keys("Page_Down"); g.pump(50)
    keys("Return"); g.pump(300)
    GLib.timeout_add(100, Gtk.main_quit)
GLib.timeout_add(300, lambda: (seq(), False)[1])
Gtk.main()
for s in said: print("SAID:",s)
files=os.listdir(out); print("files",files)
from gi.repository import GdkPixbuf
pb=GdkPixbuf.Pixbuf.new_from_file(os.path.join(out,files[0]))
print("saved size",pb.get_width(),pb.get_height())
px=pb.get_pixels(); n=pb.get_n_channels(); rs=pb.get_rowstride()
def pix(x,y): i=y*rs+x*n; return tuple(px[i:i+3])
# rect after Right x2 (+20) then grow by 10: x=110,y=90,w=420,h=320 ; check no overlay colours (white/red outline) at border: sample
print("top-left",pix(2,2),"pt app red",pix(30,150),"pt blue",pix(pb.get_width()-30,150))
bad=0
# overlay outline would be white (255,255,255) or (230,25,25)-ish red at edge pixels
for x in range(pb.get_width()):
    for y in (0,1,2,3,pb.get_height()-1):
        if pix(x,y)==(255,255,255): bad+=1
print("white outline pixels in capture:",bad)
cb=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); print("clipboard has image path tested separately")
