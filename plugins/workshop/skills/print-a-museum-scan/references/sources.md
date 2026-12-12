# Where museum scans come from

Open collections of 3D scans, best suited first to find, download and print: an open licence, no account, an API
or stable download links, and mesh files. Counts and behaviour as checked on 2026-12-12; collections grow and APIs
change, so check what comes back.

| # | Collection | Licence | Account or key | How to search | Files |
|---|------------|---------|----------------|---------------|-------|
| 1 | [Cleveland Museum of Art](https://openaccess-api.clevelandart.org/) | CC0 for most (`share_license_status`; the same model on Sketchfab says it too) | None | Its Open Access API, `is_3d=1` | One GLB per object, about 85,000 faces, about 5 MB |
| 2 | [Smithsonian](https://3d.si.edu/) | CC0 for the 3D packages we saw | None to search its 3D files or download them; a key for the Open Access API, which holds the licence | Its 3D API, or the Open Access API | OBJ zip (full or low resolution), glTF zip, GLB, USDZ; now and then a watertight STL |
| 3 | [Sketchfab](https://sketchfab.com/) museum accounts | Per model: filter for CC0 | None to search; the person's Sketchfab account and its token to download | Its Data API v3 | glTF, GLB, USDZ |
| 4 | [Scan the World](https://scanthe.world/) | Per artefact: many CC0, some non-commercial | Downloads go through MyMiniFactory, which a person opens in their browser | Its website | STL, reviewed for printing |
| 5 | [Wikimedia Commons](https://commons.wikimedia.org/) | Per file (CC BY, CC BY-SA) | None | The MediaWiki API, `filetype:3d` | STL; uploads by anyone, not museums |
| 6 | [threedscans.com](https://threedscans.com/) | **None stated** | None | Its WordPress API, then each scan's page | STL or OBJ zips, 19 to 78 MB |

## 1. Cleveland Museum of Art

224 sculptures (480 objects in all) with a 3D model, each with a direct GLB link and its hash.

```sh
curl -s 'https://openaccess-api.clevelandart.org/api/artworks/?is_3d=1&type=Sculpture&limit=100&skip=0' |
  jq -r '.data[] | select(.models.mobile.url) | [.accession_number, .share_license_status, .title, .models.mobile.url] | @tsv'
curl -s 'https://openaccess-api.clevelandart.org/api/artworks/?is_3d=1&q=buddha' | jq ...   # by words too
```

- The file: `data[].models.mobile.url`, with `models.mobile.sha256`: check it after the download
  (`shasum -a 256`). `models` isn't in the API's documentation, and some objects lack it.
- The licence: `share_license_status` covers the images by the API's documentation. The same model on Sketchfab
  (`data[].sketchfab_id`) states the model's own licence: `curl -s https://api.sketchfab.com/v3/models/<id> | jq
  .license.label`. Most say CC0 Public Domain; a few say CC BY.
- "Mobile" is a reduced mesh, about 85,000 faces: plenty for a print at 0.4 mm.

## 2. Smithsonian

About 1,900 open-access objects with 3D models, a few dozen of them sculptures (busts and statues from the
National Portrait Gallery and the art museums), the rest fossils, tools, aircraft parts, specimens.

```sh
# Search its 3D files: no key. Keep the downloadable ones.
curl -s 'https://3d-api.si.edu/api/v1.0/content/file/search?q=bust&rows=100' |
  jq -r '.rows[].content | select(.usage == "Download3D") | [.quality, .file_type, .uri] | @tsv'
```

- **The files:** `usage == "Download3D"` rows are `Full_resolution` (an OBJ zip, 17 MB to over 1 GB) and
  `Low_resolution` (a 150,000-face OBJ or glTF zip, or a GLB, around 8 MB). Take the low resolution one first. A
  `*_draco.glb` is Draco-compressed; Blender reads it. A "Water_tight" STL, when there is one, is the best start.
- **The licence** is in the Open Access API, which needs a key: the person signs up for a free api.data.gov key
  (`DEMO_KEY` answers a few requests an hour). The licence is in
  `response.rows[].content.descriptiveNonRepeating.online_media.media[]`, the item whose `type` is `3d_voyager`:
  `usage.access` (`CC0`), with its files in `resources[]`.

  ```sh
  printf 'url = "https://api.si.edu/openaccess/api/v1.0/search?q=online_media_type:%%223D%%20Models%%22%%20AND%%20bust&rows=20&api_key=%s"\n' \
    "$SI_API_KEY" | curl -s -K - | jq '.response.rows[] | {title, access: [.content.descriptiveNonRepeating.online_media.media[]? | select(.type == "3d_voyager") | .usage.access]}'
  ```

  The key goes through curl's config on stdin, so it stays out of the command line.
- **Its metadata varies**: categories are spelt several ways or missing; go by the file names (`full_resolution-obj`,
  `150k-4096-obj`, `_draco.glb`).
- Use curl's own User-Agent. 3d-api.si.edu refuses requests that pretend to be a browser, and si.edu's web pages
  refuse curl; a page that refuses is the person's to open.
- Its scans are textured photogrammetry: expect open undersides and holes, which `prep_scan.py` closes.

## 3. Sketchfab museum accounts

Many museums post their scans here. Search needs nothing; downloading needs the person's Sketchfab account.

```sh
curl -s 'https://api.sketchfab.com/v3/search?type=models&downloadable=true&license=cc0&categories=cultural-heritage-history&q=bust' |
  jq -r '.results[] | [.uid, .license.label, .user.username, .name, .archives.glb.faceCount, .archives.glb.size] | @tsv'
curl -s 'https://api.sketchfab.com/v3/search?type=models&downloadable=true&user=artsmia' | jq ...   # one museum
```

- **Filters:** `license` (`cc0`, `by`, `by-sa`, `by-nc`, `by-nc-sa`, ...), `user`, `categories`, `q`,
  `archives_max_face_count`. 24 results a page; `next` is the next page's URL.
- **Museums with downloadable models, mostly CC0:** `clevelandart`, `artsmia` (Minneapolis Institute of Art),
  `WirtualneMuzeaMalopolski` (Małopolska's museums), `museesaintraymond` (Toulouse), `smkmuseum` (National Gallery of
  Denmark). Mostly CC BY or non-commercial: `britishmuseum` (BY-NC-SA), `kmkg-mrah` (Brussels, BY-NC-SA),
  `Museovirasto` (Finnish Heritage Agency, BY), `parismusees` (BY).
- **Downloading:** `GET https://api.sketchfab.com/v3/models/<uid>/download` with `Authorization: Token <token>`
  answers 401 without it. The token belongs to the person's account (their Sketchfab settings); they keep it, and
  it never goes into a command line, chat or log:

  ```sh
  printf 'header = "Authorization: Token %s"\n' "$SKETCHFAB_TOKEN" |
    curl -s -K - "https://api.sketchfab.com/v3/models/$UID/download" | jq -r '.glb.url // .gltf.url'
  ```

  The link it returns lasts 300 seconds: download straight away, and don't keep the link. Sketchfab's guidelines
  ask that the model's licence and author be shown: put both in the project's README.
- Without a token, the person downloads from the model's page in their browser.

## 4. Scan the World

The largest collection of sculpture scans for printing (over 18,000), from museums and the people who visit them,
each reviewed for printing.

- Browse or search at [scanthe.world](https://scanthe.world/); its collection has an "Open access" filter.
- Each artefact's page states its licence: many are CC0, others non-commercial (the Venus de Milo is CC BY-NC-SA).
- The download button goes to MyMiniFactory, which sits behind a bot check and asks for an account: the person
  downloads it in their browser and hands over the file. Its API's download links need a signed-in person too, and
  its guidelines ask those who'd automate it to get in touch. Never get round it.

## 5. Wikimedia Commons

About 12,000 3D files, 1,800 of them matching "sculpture", every one an STL.

```sh
curl -s 'https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch=filetype:3d%20sculpture&gsrnamespace=6&gsrlimit=50&prop=imageinfo&iiprop=url|size|extmetadata&format=json' |
  jq -r '.query.pages[] | [.title, .imageinfo[0].extmetadata.LicenseShortName.value, .imageinfo[0].size, .imageinfo[0].url] | @tsv'
```

Anyone can upload, so read the file's page for who made the scan as well as its licence.

## 6. threedscans.com

134 scans of sculptures, made freely available as STL or OBJ zips, but the site states no licence. Treat each as "none
stated": a print for the person, nothing shared or sold. The download link is on each scan's page (`div.stlDL a`).

## Not suited

- **The Met:** most of its 3D models are open access, the museum says, but it offers no download route we could find
  (a viewer on each object's page); its Thingiverse account licenses each thing on its own.
- **Europeana:** a search across collections (an account for its key) that points to files on other hosts:
  discovery only.
- **Open Heritage 3D** (sites and buildings, many gigabytes, links by email), **MorphoSource** (natural history,
  file-use agreements), the **Stanford 3D Scanning Repository** and **Digital Michelangelo** (research use only).
