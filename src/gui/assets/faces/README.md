# Face assets

The active portraits were extracted from the supplied **green-background attachment**, in its original **7 rows × 8 columns** order. All 56 files are **256 × 256 RGBA PNGs** with transparent backgrounds, centered without stretching and with 12% framing padding. Existing face IDs, filenames, character names, and manifest mappings are unchanged.

The attachment was processed with the built-in imagegen background-extraction tool because its original bytes were not available on disk. This is an AI-assisted extraction, so small illustration details can differ from the attachment. The cleaned working sheet is `source/faces_sheet_extracted.png`; `source/faces_sheet_extracted_bounds.json` records each portrait's tight bounds in row order.

Cleanup uses a 90% alpha threshold, a 1 px opening and inward edge cleanup to remove extraction speckles, and a **0.35 px alpha feather** at sheet resolution. RGB channels are neutral grayscale throughout, so no green or other color spill can remain, including in partly transparent edges. White faces and clothing remain opaque. The feather is applied only to transparency, keeping facial details crisp.

`_contact_sheet.png` previews every final portrait with its existing ID and character name. Choose **View → Reload Faces** (`Ctrl+Shift+R`) in the running app to load the replacements.

## Sources and extraction

`source/faces_sheet.jpg` is the untouched legacy white-background source (901 × 1200), SHA-256 `1d92742fa3359dd58048c39883304417f43b4a9c864f133df7188a5bda8691d9`. It is retained for reference. Running the old `slice_faces --input .../faces_sheet.jpg` command restores the old white-sheet extraction, so it should not be used to rebuild the active portraits.

The imagegen prompt requested background extraction from the original green attachment: exactly 56 busts in the same order, preserve faces/clothing/poses/accessories, remove the green background and enclosed green gaps, retain opaque white details, use actual transparency and very slight feathering, suppress color spill, and avoid dots, halos, labels, or added artwork. Deterministic alpha cleanup removed the remaining extraction speckles before cropping.

To recrop one portrait from the cleaned transparent source, use its recorded bounds, add 4 px on each side, center it on a transparent square whose side is `ceil(max(padded_width, padded_height) * 1.12)`, then resize to 256 × 256. Preserve the existing alpha channel; do not flood-fill white pixels. Edge portraits retain only artwork available in the attachment/extraction.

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
