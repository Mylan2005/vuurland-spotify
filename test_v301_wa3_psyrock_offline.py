"""Psyrock strict show selection, timezone, publication cutoff and cursor."""
from datetime import datetime, timezone
from copy import deepcopy
from unittest.mock import patch
import v301_wa3_psyrock as w
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN

now=datetime(2026,12,9,12,tzinfo=timezone.utc) # Wednesday, day 3
base=3*86400
start="audio/Psyrock/Pink Floyd - Breathe.mp3"
end="audio/Psyrock/Led Zeppelin - No Quarter.mp3"
other="audio/School Bus/Other.mp3"
d={"updated":datetime(2026,12,8,12,tzinfo=timezone.utc).timestamp(),
   "week":True,"period":604800,"tz":"Europe/Paris","skipOffset":0,
   "randomDays":[False]*7,
   "weekShows":[{"day":2,"t":"03:00","end":"06:00","name":"Psyrock","playlists":["Psyrock"]}],
   "order":[start,other,start,"fillers/jingle.mp3",end,other,end],
   "starts":[base+10700,base+10800,base+10820,base+11000,base+12000,base+12500,base+21600],
   "library":{"music":[{"src":start,"artist":"Pink Floyd","title":"Breathe"},
                       {"src":end,"artist":"Led Zeppelin","title":"No Quarter"},
                       {"src":other,"artist":"Other","title":"Other song"}]}}
p=w.parse_program(d,now)
assert p==[("Led Zeppelin","No Quarter"),("Pink Floyd","Breathe")]
current=[(a+"|||"+t,a,t) for a,t in p]
cache={}
assert w.new_arrivals(p,current,cache)==current
assert w.new_arrivals(p,current,cache)==[]
for key,value in [("skipOffset",30),("week",False),("tz","UTC"),("period",86400),("starts",[1])]:
    bad=deepcopy(d);bad[key]=value
    assert w.parse_program(bad,now)==[]
bad=deepcopy(d);bad["weekShows"][0]["name"]="School Bus"
assert w.parse_program(bad,now)==[]
bad=deepcopy(d);bad["updated"]=datetime(2026,12,9,10,tzinfo=timezone.utc).timestamp()
assert w.parse_program(bad,now)==[]
assert w.parse_program(d,datetime(2026,12,9,3,tzinfo=timezone.utc))==[]
assert "wa3_psyrock" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["wa3_psyrock"]==BRONNEN["wa3_psyrock"]=="Wa3 Psyrock"
print("Wa3: exact elapsed Psyrock slot, metadata only, persistent cursor and no other shows")
