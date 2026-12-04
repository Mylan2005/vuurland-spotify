from v265_credit_search import exact_collaboration, search_rescue, optional_article_title

assert exact_collaboration("Alpha and Beta ft. Gamma", ["Alpha","Beta","Gamma","Delta"])
assert exact_collaboration("Alpha; Beta", ["Alpha","Beta"])
assert exact_collaboration("Alpha, Beta", ["Alpha","Beta"])
assert not exact_collaboration("Alpha and Beta ft. Gamma", ["Alpha","Beta"])
assert not exact_collaboration("Alpha and Beta", ["Beta","Alpha"])
assert not exact_collaboration("Alpha & Beta", ["Alpha & Beta"])
assert not exact_collaboration("Alpha, Beta", ["Alpha","Betamax"])
assert search_rescue("Alpha; Beta","Long Song",{}, "original",0) == "original"
q = search_rescue("Alpha; Beta","Long Song",{}, "original",1)
assert q == '"Alpha" "Long Song"'
assert search_rescue("Alpha; Beta","Long Song",{"queries":[q]}, "original",2) != q
assert optional_article_title("The Long Road","Long Road")
assert not optional_article_title("The One","One")
assert not optional_article_title("Long Road","Long Road Again")
print("V265 offline credit/search checks passed")

from v265_credit_search import typo_title, diagnostics, learn_recording, learned_name, retry_relevant
assert typo_title("Walking through the night","Walking through the nihgt")
assert typo_title("Walking through the night","Walking through the nighht")
assert not typo_title("Walking through the night","Walking through the light")
assert not typo_title("Night","Nihgt")
assert diagnostics("Alpha","Long Song",[]) == "no_results"
track = {"name":"Long Song","artists":[{"name":"Alpha New","id":"A"*22}],"id":"B"*22,"external_ids":{"isrc":"USABC1234567"}}
cache={}
learn_recording(cache,"Alpha","Long Song",track,"exact title")
assert learned_name(cache,"Alpha") is None
learn_recording(cache,"Alpha","Second Song",dict(track,name="Second Song"),"exact title")
assert learned_name(cache,"Alpha") == "Alpha New"
learn_recording(cache,"Alpha","Third Song",dict(track,name="Third Song",artists=[{"name":"Other","id":"C"*22}]),"exact title")
assert learned_name(cache,"Alpha") is None
assert retry_relevant("Alpha; Beta","Song")
assert not retry_relevant("Alpha","Song")

# Historical retries must not infer errors from ordinary long titles or bands.
assert not retry_relevant("Alpha", "All Things All At Once Remix")
assert not retry_relevant("Alpha & Beta", "Herside Story")
assert not retry_relevant("Alpha", "Walking Through The Night")
assert not retry_relevant("Alpha feat. Beta", "Long Song (Live)")
assert retry_relevant("Alpha feat. Beta", "Long Song")

from v265_credit_search import featured_remix_queries, featured_remix_core
assert featured_remix_core("Long Song Remix (feat. Beta)") == "Long Song"
assert featured_remix_core("Long Song - Remix") == "Long Song"
assert featured_remix_core("Long Song (Remix)") == "Long Song"
assert featured_remix_core("Long Song") is None
assert featured_remix_core("Long Song Live Remix") is None
assert featured_remix_core("Long Song (Acoustic Remix)") is None
queries=[]
for attempt in range(3):
    q=featured_remix_queries("Alpha feat. Beta","Long Song Remix",{"queries":queries},attempt)
    assert q not in queries and "remix" in q.lower()
    queries.append(q)

from v265_credit_search import semicolon_credits, exact_semicolon_collaboration, semicolon_query
assert semicolon_credits("Surname, Name; Beta; Gamma") == ["Surname, Name","Beta","Gamma"]
assert exact_semicolon_collaboration("Surname, Name; Beta; Gamma", ["Name Surname","Beta","Gamma"])
assert exact_semicolon_collaboration("Surname, Name; Beta; Gamma", ["Name Surname","Gamma","Beta","Delta"])
assert not exact_semicolon_collaboration("Surname, Name; Beta; Gamma", ["Name Surname","Beta"])
assert not exact_semicolon_collaboration("Surname, Name; Beta; Gamma", ["Beta","Name Surname","Gamma"])
assert not exact_semicolon_collaboration("Surname, Name; Beta", ["Name Surname","Betamax"])
assert not exact_semicolon_collaboration("Surname, Name; Beta", ["Surname","Name","Beta"])
assert not semicolon_credits("Crosby, Stills & Nash")
assert not semicolon_credits("Alpha;")
q=semicolon_query("Surname, Name; Beta","Long Song",{},0)
assert 'Name Surname' in q
assert semicolon_query("Surname, Name; Beta","Long Song",{"queries":[q]},1) != q

from v265_credit_search import explicit_cross_credit
from v272_general_recovery import bare_live_fallback, long_title_reordered
assert exact_collaboration("Alpha x Beta × Gamma", ["Alpha","Beta","Gamma"])
assert not exact_collaboration("Alpha x Beta", ["Alpha","Other"])
assert explicit_cross_credit("Alpha x Beta x Patrick Page", ["Alpha","Beta","Patrick Paige II"], "Supply", "Supply")
assert not explicit_cross_credit("Alpha x Beta x Patrick Page", ["Alpha","Other","Patrick Paige II"], "Supply", "Supply")
assert not explicit_cross_credit("Alpha x Beta x Patrick Page", ["Alpha","Beta","Patrick Paige II"], "Supply", "Demand")
assert long_title_reordered("Happiness: We're In This Together", "Happiness: We're All in It Together")
assert not long_title_reordered("Happiness: We're In This Together", "Happiness: We're Not In This Together")
assert not long_title_reordered("Happiness: We're In This Together", "Happiness: We're In This Forever")
assert bare_live_fallback("All in the Mind (live)", "remaster", 1, True, True, "All in the Mind")
assert not bare_live_fallback("All in the Mind (live)", "remaster", 0, True, True, "All in the Mind")
assert not bare_live_fallback("All in the Mind (live at London)", "remaster", 1, True, True, "All in the Mind")
assert not bare_live_fallback("All in the Mind (live)", "remix", 1, True, True, "All in the Mind")
assert not bare_live_fallback("All in the Mind (live)", "remaster", 1, False, True, "All in the Mind")
