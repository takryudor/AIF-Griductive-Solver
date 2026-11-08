# Face assets

Detected layout: **automatic projection: 7 rows × 8 columns**, numbered left-to-right, top-to-bottom. Every portrait is 256 × 256 RGBA, with 12% square framing padding and no distortion. The supplied sheet already cuts a few outer sleeves at its left/right edges; the portraits preserve its artwork.

The untouched original is `source/faces_sheet.jpg` (901 × 1200). Its SHA-256 is `1d92742fa3359dd58048c39883304417f43b4a9c864f133df7188a5bda8691d9`. The seven ink bands are approximately y=73–192, 224–348, 377–503, 529–660, 696–817, 844–973, and 1002–1129. Horizontal pitch is approximately 116 px; automatic mode refines separators per row to retain wide sleeves. A constant 1 px gray scanner line at x=900 is trimmed from the working copy only. The pale bottom watermark is excluded by the foreground contrast threshold.

Background removal: **on**. The source has a solid white background. Flooding removes only edge-connected pixels within 32 RGB levels of that background; enclosed white facial and clothing details remain opaque. Foreground detection requires an 80-level background difference and does not recolor retained pixels.

## Rebuild

```bash
python -m src.gui.tools.slice_faces --input src/gui/assets/faces/source/faces_sheet.jpg --mode auto --remove-bg --size 256 --expected 56
```

The command is idempotent and writes all portraits, `manifest.json`, this README, and `_contact_sheet.png`. View the contact sheet after replacing a source. An unexpected detected count aborts before writing output; no faces are padded or discarded.

For a truly uniform replacement sheet, use `--rows R --cols C --margin M --gutter G`; `--margin left,top,right,bottom` supports asymmetric borders. Grid mode validates nonempty cells. Automatic mode uses background projections, consensus columns, and local whitespace valleys. Tiny isolated marks shorter than 2% of the image height are treated as noise.

## Replace or remap

1. For one portrait, replace its PNG below with a 256 × 256 RGBA square, keeping the filename.
2. To remap artwork, edit only an entry's `file` in `manifest.json`, keeping `id` stable. Set `character` to the intended roster name for documentation. Paths stay inside this folder.
3. To change character identity, edit `src/gui/mock/roster.py` and keep `face_id` stable. Rebuild the sheet to regenerate the manifest and this table in roster order.
4. Choose **View → Reload Faces** (`Ctrl+Shift+R`) to invalidate the runtime caches. Missing/corrupt files show deterministic initial placeholders and one aggregate log warning.

## Mapping

| Face id | File | Character | Profession |
| --- | --- | --- | --- |
| face_01 | face_01.png | Adera | Botanist |
| face_02 | face_02.png | Alven | Architect |
| face_03 | face_03.png | Ameli | Baker |
| face_04 | face_04.png | Anric | Cartographer |
| face_05 | face_05.png | Arlen | Carpenter |
| face_06 | face_06.png | Asora | Chemist |
| face_07 | face_07.png | Avelin | Ceramicist |
| face_08 | face_08.png | Avren | Clockmaker |
| face_09 | face_09.png | Belia | Composer |
| face_10 | face_10.png | Belric | Cook |
| face_11 | face_11.png | Benora | Courier |
| face_12 | face_12.png | Braven | Dancer |
| face_13 | face_13.png | Breni | Designer |
| face_14 | face_14.png | Brevin | Doctor |
| face_15 | face_15.png | Briela | Electrician |
| face_16 | face_16.png | Brylen | Engineer |
| face_17 | face_17.png | Calen | Farmer |
| face_18 | face_18.png | Calira | Florist |
| face_19 | face_19.png | Casen | Gardener |
| face_20 | face_20.png | Celori | Geologist |
| face_21 | face_21.png | Cerin | Glassmaker |
| face_22 | face_22.png | Coravi | Illustrator |
| face_23 | face_23.png | Corlen | Jeweler |
| face_24 | face_24.png | Cyra | Journalist |
| face_25 | face_25.png | Daelin | Librarian |
| face_26 | face_26.png | Danori | Locksmith |
| face_27 | face_27.png | Davren | Mechanic |
| face_28 | face_28.png | Delia | Meteorologist |
| face_29 | face_29.png | Deren | Musician |
| face_30 | face_30.png | Elari | Nurse |
| face_31 | face_31.png | Elven | Optician |
| face_32 | face_32.png | Emori | Painter |
| face_33 | face_33.png | Enric | Paramedic |
| face_34 | face_34.png | Evara | Pharmacist |
| face_35 | face_35.png | Faelin | Photographer |
| face_36 | face_36.png | Felori | Pilot |
| face_37 | face_37.png | Fenna | Plumber |
| face_38 | face_38.png | Ferin | Potter |
| face_39 | face_39.png | Galen | Programmer |
| face_40 | face_40.png | Galori | Researcher |
| face_41 | face_41.png | Gavren | Sculptor |
| face_42 | face_42.png | Gelia | Seamster |
| face_43 | face_43.png | Harin | Shipwright |
| face_44 | face_44.png | Helora | Shoemaker |
| face_45 | face_45.png | Ilven | Surveyor |
| face_46 | face_46.png | Ivara | Teacher |
| face_47 | face_47.png | Jalen | Technician |
| face_48 | face_48.png | Jemori | Translator |
| face_49 | face_49.png | Kaelin | Veterinarian |
| face_50 | face_50.png | Kelora | Watchmaker |
| face_51 | face_51.png | Larin | Weaver |
| face_52 | face_52.png | Levari | Woodworker |
| face_53 | face_53.png | Mavren | Writer |
| face_54 | face_54.png | Melori | Zoologist |
| face_55 | face_55.png | Navin | Archivist |
| face_56 | face_56.png | Nelora | Astronomer |
