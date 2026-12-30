"""Eerlijke, herstartbestendige bronrotatie voor de gedeelde Vuurland-wachtrij.

Dit verandert geen queue-item, FIFO-volgnummer, Spotify-budget of cachebeleid.
Binnen elke bron geldt strikt de bestaande _v116_fifo_seq; tussen bronnen
krijgt de eerstvolgende bron na de laatst verwerkte bron voorrang.
"""


def _fifo_sort_key(pair):
    # Nog nooit gezochte nummers behouden voorrang op retries; FIFO en
    # originele queue-index beslissen binnen iedere groep.
    return (
        bool(pair[1].get("_v270_retry")) or int(pair[1].get("_v34_search_variant", 0) or 0) > 0,
        pair[1].get("_v116_fifo_seq", 10**30), pair[0],
    )


def fair_source_candidates(queue, source_order, last_source, *, only_source=None):
    """Geef (index, item) in bronrotatie, met FIFO binnen iedere bron.

    Onbekende bron of ongeldige queue-items blijven buiten de selectie;
    de bestaande aanvoer- en validatieregels blijven de bron van waarheid.
    """
    sources = tuple(source_order)
    if not sources:
        return []
    # Als de strikte beurtrol de bron al gekozen heeft, is de projectie
    # van de oude interleaved volgorde op die bron exact haar gesorteerde
    # FIFO-groep. Verzamel en sorteer alleen die groep; behoud echte indices.
    if only_source is not None:
        if only_source not in sources:
            return []
        group = [
            (index, item) for index, item in enumerate(queue)
            if isinstance(item, dict) and item
            and str(item.get("source") or "vuurland").strip() == only_source
        ]
        group.sort(key=_fifo_sort_key)
        return group

    groups = {source: [] for source in sources}
    for index, item in enumerate(queue):
        if not isinstance(item, dict) or not item:
            continue
        source = str(item.get("source") or "vuurland").strip()
        if source in groups:
            groups[source].append((index, item))
    for group in groups.values():
        # v228: een nummer dat al zonder betrouwbare match werd gezocht,
        # mag niet opnieuw alle nog ongeteste nummers van dezelfde bron
        # blokkeren. Vroeger werd het na een retry achteraan gezet, maar
        # opnieuw naar voren gesorteerd op zijn oudste FIFO-volgnummer.
        # FIFO blijft strikt binnen de groepen "nog nooit gezocht" en
        # "retry"; een retry blijft bewaard, maar komt later aan bod.
        group.sort(key=_fifo_sort_key)

    start = ((sources.index(last_source) + 1) % len(sources)
             if last_source in sources else 0)
    rotated = sources[start:] + sources[:start]
    candidates = []
    depth = 0
    while True:
        added = False
        for source in rotated:
            if depth < len(groups[source]):
                candidates.append(groups[source][depth])
                added = True
        if not added:
            return candidates
        depth += 1
