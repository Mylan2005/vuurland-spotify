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
