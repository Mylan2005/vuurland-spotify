"""Read-only public laut.fm sample; no Spotify or state files."""
import json
from concurrent.futures import ThreadPoolExecutor

ACTIVE = ["beach-house-radio","slowdive-radio","cocteau-twins-radio","current-joys-radio","mazzy-star-radio","cigarettes-after-sex-radio","m83-radio","beabadoobee-radio","alex-g-radio","mac-demarco-radio","editors-radio","interpol-radio","fontaines-d-c-radio","placebo-radio","joy-division-radio","new-order-radio","nothing-but-thieves-radio","depeche-mode-radio","black-country-new-road-radio","bon-iver-radio","big-thief-radio","phoebe-bridgers-radio","boygenius-radio","sufjan-stevens-radio","elliott-smith-radio","jeff-buckley-radio","mitski-radio","hozier-radio","michael-kiwanuka-radio","massive-attack-radio","portishead-radio","blood-orange-radio","boards-of-canada-radio","alt-j-radio","clairo-radio","mgmt-radio","popklub","a_passing_feeling","indieandmore","schallgrenzen","radioaktiv","herzrasenfm","the-cure-radio","radiohead-radio","my-bloody-valentine-radio","the-smiths-radio","death-cab-for-cutie-radio","tame-impala-radio"]
# Owner-disabled 26 December; excluded from both active and trial audits.
OWNER_DISABLED = ["indie_experience"]
TRIAL = ["ruleofthree","fka-twigs-radio","bjoerk-radio","championshipvinyl","1000indie","cure","radio-shadowplay","anna-von-hausswolff-radio","tonaktiv","eins","popadelica","beautifulsounds"]

def main():
    import os
    # The sync module requires a client ID on import; no real credentials are supplied.
    os.environ['SPOTIFY_CLIENT_ID'] = 'public-radio-audit-no-spotify'
    os.environ.pop('SPOTIFY_REFRESH_TOKEN', None)
    import vuurland_sync as sync
    def no_spotify(*args, **kwargs):
        raise AssertionError('Spotify is forbidden in the public radio audit')
    sync.spotify_request = no_spotify
    from vuurland_music_policy import global_music_reject_reason
    def inspect(pair):
        group, slug = pair
        rows = sync.get_laut_fm_station_tracks(slug, slug)
        rejected = []
        accepted = []
        for artist, title in rows:
            reason = (global_music_reject_reason(artist, title)
                      or ("German vocal" if sync.is_confirmed_german_vocal(artist,title) else "")
                      or ("non-music" if sync.v276_non_music("laut_fm_"+slug.replace("-","_"),artist,title) else ""))
            if reason:
                rejected.append([artist,title,reason])
            else:
                accepted.append([artist,title])
        return {"group":group,"slug":slug,"count":len(rows),"artists":len({a.casefold() for a,t in rows}),
                "accepted":len(accepted),"rejected":len(rejected),"examples":accepted[:15],
                "rejected_examples":rejected[:8]}
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(inspect, [("active",s) for s in ACTIVE]+[("trial",s) for s in TRIAL]))
    for result in results:
        print("LAUTFM_AUDIT "+json.dumps(result,ensure_ascii=False),flush=True)
    assert len(results) == len(ACTIVE) + len(TRIAL)
    print('LAUTFM_AUDIT_COMPLETE', len(results), flush=True)

if __name__ == "__main__":
    main()
