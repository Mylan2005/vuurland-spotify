from v272_general_recovery import *
assert non_music("Advertising","Satellite TV commercial 1995")
assert non_music("News","Evening ABC News broadcast")
assert not non_music("News","Love")
assert not non_music("Band","TV commercial")
assert numbered_duplicate("Artist Name","16 Artist Name Actual Song")=="Actual Song"
assert not numbered_duplicate("Artist Name","16 Actual Song")
assert complete_unseparated_guests("Band feat. Guest One Guest Two & Guest Three",["Band","Guest One","Guest Two","Guest Three"])
assert not complete_unseparated_guests("Band feat. Guest One Guest Two & Guest Three",["Band","Guest One","Guest Three"])
assert inch_form("Song (7 inch version)")==inch_form('Song - 7" Edit')
assert inch_form("Song (7 inch version)")!=inch_form("Song (12 inch version)")
assert named_mix_core("Actual Song (Named Person Edit)")=="Actual Song"
assert not named_mix_core("Actual Song (Live Remix)")
assert punctuation_artist("Bremer McCoy","Bremer/McCoy")
assert connector_title("Alpha Omega","Alpha & Omega")
assert not connector_title("Alpha Omega","Alpha & Beta")
assert not connector_title("Alpha Live","Alpha & Live")
assert not punctuation_artist("Band / Guest","Band Guest")
state={}
remember_query(state,"a")
assert avoid_repeat(state,"a",["b"],1)=="b"
print("V272 structural metadata and retry tests passed")
