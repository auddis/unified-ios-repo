# Unified iOS Sideloading Repo

An auto-updated, unified AltStore / SideStore / Feather / ESign / KSign / LiveContainer repository combining **32 curated iOS sideloading sources** into a single `repo.json`.

## Source URL

Copy and paste this URL into any iOS sideloading app:

```text
https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json
```

### One-Click Add

- **AltStore**: `altstore://source?url=https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json`
- **SideStore**: `sidestore://source?url=https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json`
- **Feather**: `feather://source/https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json`
- **KSign**: `ksign://source?url=https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json`
- **LiveContainer**: `livecontainer://source?url=https://raw.githubusercontent.com/auddis/unified-ios-repo/main/repo.json`

## Included Sources (32)

1. driftywinds' AltStore Repo
2. CyPwn IPA Library
3. SideStore Team Picks
4. Apollo for Reddit
5. iTorrent Source
6. Sidelix App Store
7. DELvEK.NET
8. StikDebug Source
9. gterm
10. Build Store
11. AltGallery
12. ShrubSign Repository
13. YouMod Repo
14. EduAlexxis Apps
15. SideloadLabs Repo
16. VortX
17. Nuvio Enhanced Repo
18. DanielTheManiel's Repo
19. 🍻 » Bitte ein Git! Repo 🗿
20. SEU repository
21. Altmaker by RipeStore
22. pokerecomp
23. YouProEXTRA
24. TTJB IPA Repo
25. IPALibrary Source
26. IPA Vault
27. Shrubbery's iOSVIZOR Source
28. Shrubbery's IPAOMTK Source
29. Moe's App Hub — Shrubbery
30. Octave
31. Shrubify
32. itslevii

## How Auto-Sync Works

- Source URLs are listed in [`sources.txt`](sources.txt).
- [`.github/workflows/update-repo.yml`](.github/workflows/update-repo.yml) runs [`scripts/merge_sources.py`](scripts/merge_sources.py) every 6 hours (and on any push to `sources.txt`), normalizing schemas, filtering entries without valid download URLs, and merging versions into [`repo.json`](repo.json).
- Per-source sync diagnostics are written to [`sources-status.json`](sources-status.json).
