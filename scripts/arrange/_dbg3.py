
import sys, time
sys.path.insert(0, r"D:\Workspace\vocaloid-song\scripts\arrange")
import build_song as B
song=B.build(); ok,rows,cover=B.structure_check()
t=time.time()
y,mx,info=B.render_range(song,33,34,pre_bars=0,post_bars=0)
a=B.analyze(y)
lead=B.lead_alignment(song)
B.write_report(song,y,a,info,ok,rows,{},mx,None,lead)
print("bars33-34", len(y), round(time.time()-t,1),"s", a["peak_db"], a["lufs"], a["clipped"])
