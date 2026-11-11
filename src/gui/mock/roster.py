"""Original mock characters; tuple position is the source face-sheet order."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Character:
    """Identity only: no verdict or clue belongs in the public roster."""

    name: str
    profession: str
    face_id: str


ROSTER: tuple[Character, ...] = (
    Character("Adera", "Botanist", "face_01"),
    Character("Alven", "Architect", "face_02"),
    Character("Ameli", "Baker", "face_03"),
    Character("Anric", "Cartographer", "face_04"),
    Character("Arlen", "Carpenter", "face_05"),
    Character("Asora", "Chemist", "face_06"),
    Character("Avelin", "Ceramicist", "face_07"),
    Character("Avren", "Clockmaker", "face_08"),
    Character("Belia", "Composer", "face_09"),
    Character("Belric", "Cook", "face_10"),
    Character("Benora", "Courier", "face_11"),
    Character("Braven", "Dancer", "face_12"),
    Character("Breni", "Designer", "face_13"),
    Character("Brevin", "Doctor", "face_14"),
    Character("Briela", "Electrician", "face_15"),
    Character("Brylen", "Engineer", "face_16"),
    Character("Calen", "Farmer", "face_17"),
    Character("Calira", "Florist", "face_18"),
    Character("Casen", "Gardener", "face_19"),
    Character("Celori", "Geologist", "face_20"),
    Character("Cerin", "Glassmaker", "face_21"),
    Character("Coravi", "Illustrator", "face_22"),
    Character("Corlen", "Jeweler", "face_23"),
    Character("Cyra", "Journalist", "face_24"),
    Character("Daelin", "Librarian", "face_25"),
    Character("Danori", "Locksmith", "face_26"),
    Character("Davren", "Mechanic", "face_27"),
    Character("Delia", "Meteorologist", "face_28"),
    Character("Deren", "Musician", "face_29"),
    Character("Elari", "Nurse", "face_30"),
    Character("Elven", "Optician", "face_31"),
    Character("Emori", "Painter", "face_32"),
    Character("Enric", "Paramedic", "face_33"),
    Character("Evara", "Pharmacist", "face_34"),
    Character("Faelin", "Photographer", "face_35"),
    Character("Felori", "Pilot", "face_36"),
    Character("Fenna", "Plumber", "face_37"),
    Character("Ferin", "Potter", "face_38"),
    Character("Galen", "Programmer", "face_39"),
    Character("Galori", "Researcher", "face_40"),
    Character("Gavren", "Sculptor", "face_41"),
    Character("Gelia", "Seamster", "face_42"),
    Character("Harin", "Shipwright", "face_43"),
    Character("Helora", "Shoemaker", "face_44"),
    Character("Ilven", "Surveyor", "face_45"),
    Character("Ivara", "Teacher", "face_46"),
    Character("Jalen", "Technician", "face_47"),
    Character("Jemori", "Translator", "face_48"),
    Character("Kaelin", "Veterinarian", "face_49"),
    Character("Kelora", "Watchmaker", "face_50"),
    Character("Larin", "Weaver", "face_51"),
    Character("Levari", "Woodworker", "face_52"),
    Character("Mavren", "Writer", "face_53"),
    Character("Melori", "Zoologist", "face_54"),
    Character("Navin", "Archivist", "face_55"),
    Character("Nelora", "Astronomer", "face_56"),
)
