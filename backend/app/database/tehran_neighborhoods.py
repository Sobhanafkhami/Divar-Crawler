"""Curated reference mapping of Tehran neighborhoods to Tehran's 22 municipal districts.

Divar exposes neighborhood names (e.g. 'نیروی هوایی (پیروزی)') under `district_persian`
rather than municipal districts ('منطقه ۱' .. 'منطقه ۲۲'). This table preserves exact
mappings and leaves unknown neighborhoods unmapped (NULL) rather than guessing.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NeighborhoodRef:
    """Reference entry for a Tehran neighborhood."""

    original_name: str
    slug: str
    district_number: int
    aliases: tuple[str, ...] = ()

    @property
    def district_label(self) -> str:
        return f"منطقه {self.district_number}"


TEHRAN_NEIGHBORHOODS: tuple[NeighborhoodRef, ...] = (
    # District 1
    NeighborhoodRef("تجریش", "tajrish", 1),
    NeighborhoodRef("نیاوران", "niavaran", 1),
    NeighborhoodRef("فرمانیه", "farmanieh", 1),
    NeighborhoodRef("آجودانیه", "ajoodanieh", 1),
    NeighborhoodRef("زعفرانیه", "zaferanieh", 1),
    NeighborhoodRef("ولنجک", "velenjak", 1),
    NeighborhoodRef("الهیه", "elahieh", 1, ("فرشته",)),
    NeighborhoodRef("قیطریه", "qeytarieh", 1),
    NeighborhoodRef("اندرزگو", "andarzgoo", 1),
    NeighborhoodRef("کامرانیه", "kamranieh", 1),
    NeighborhoodRef("اقدسیه", "aghdasieh", 1),
    NeighborhoodRef("ازگل", "ozgol", 1),
    NeighborhoodRef("سوهانک", "sohanak", 1),
    NeighborhoodRef("دارآباد", "darabad", 1),
    NeighborhoodRef("دربند", "darband", 1),
    NeighborhoodRef("جماران", "jamaran", 1),
    NeighborhoodRef("اوین", "evin", 1),
    NeighborhoodRef("محمودیه", "mahmoudieh", 1),
    # District 2
    NeighborhoodRef("سعادت‌آباد", "saadat-abad", 2, ("سعادت آباد",)),
    NeighborhoodRef("شهرک غرب", "shahrak-e-gharb", 2),
    NeighborhoodRef("پونک", "poonak", 2),
    NeighborhoodRef("مرزداران", "marzdaran", 2),
    NeighborhoodRef("گیشا (کوی نصر)", "gisha", 2, ("گیشا", "کوی نصر")),
    NeighborhoodRef("ستارخان", "sattarkhan", 2),
    NeighborhoodRef("طرشت", "tarasht", 2),
    NeighborhoodRef("صادقیه", "sadeghieh", 2, ("فلکه دوم صادقیه",)),
    NeighborhoodRef("فرحزاد", "farahzad", 2),
    NeighborhoodRef("دریا", "darya", 2),
    NeighborhoodRef("توحید", "towhid", 2),
    # District 3
    NeighborhoodRef("ونک", "vanak", 3),
    NeighborhoodRef("میرداماد", "mirdamad", 3),
    NeighborhoodRef("جردن", "jordan", 3, ("آفریقا", "نلسون ماندلا")),
    NeighborhoodRef("پاسداران", "pasdaran", 3),
    NeighborhoodRef("دروس", "darrous", 3),
    NeighborhoodRef("قلهک", "gholhak", 3),
    NeighborhoodRef("اختیاریه", "ekhtiarieh", 3),
    NeighborhoodRef("ظفر", "zafar", 3),
    NeighborhoodRef("دولت", "dolat", 3, ("کلاهدوز",)),
    NeighborhoodRef("شریعتی", "shariati", 3),
    NeighborhoodRef("زرگنده", "zargandeh", 3),
    NeighborhoodRef("آرارات", "ararat", 3),
    # District 4
    NeighborhoodRef("تهرانپارس غربی", "tehranpars-gharbi", 4, ("تهرانپارس",)),
    NeighborhoodRef("تهرانپارس شرقی", "tehranpars-sharghi", 4),
    NeighborhoodRef("هروی", "heravi", 4),
    NeighborhoodRef("لویزان", "lavizan", 4),
    NeighborhoodRef("حکیمیه", "hakimieh", 4),
    NeighborhoodRef("نارمک شرقی", "narmak-sharghi", 4),
    NeighborhoodRef("قنات کوثر", "ghanat-kosar", 4),
    NeighborhoodRef("مجیدیه", "majidieh", 4),
    NeighborhoodRef("شمس‌آباد", "shams-abad", 4, ("شمس آباد",)),
    NeighborhoodRef("اوقاف", "owghaf", 4),
    NeighborhoodRef("علم و صنعت", "elm-o-sanat", 4),
    # District 5
    NeighborhoodRef("جنت‌آباد شمالی", "jannat-abad-shomali", 5, ("جنت آباد شمالی",)),
    NeighborhoodRef("جنت‌آباد مرکزی", "jannat-abad-markazi", 5, ("جنت آباد مرکزی", "جنت آباد")),
    NeighborhoodRef("جنت‌آباد جنوبی", "jannat-abad-jonoubi", 5, ("جنت آباد جنوبی",)),
    NeighborhoodRef("شهران شمالی", "shahran-shomali", 5, ("شهران",)),
    NeighborhoodRef("شهران جنوبی", "shahran-jonoubi", 5),
    NeighborhoodRef("باغ فیض", "bagh-feiz", 5),
    NeighborhoodRef("اکباتان", "ekbatan", 5),
    NeighborhoodRef("اباذر", "abazar", 5),
    NeighborhoodRef("کوی فردوس", "ferdos", 5, ("فردوس غرب", "فردوس شرق", "فردوس")),
    NeighborhoodRef("آیت‌الله کاشانی", "kashani", 5, ("کاشانی",)),
    NeighborhoodRef("بلوار فردوس", "bolvar-ferdos", 5),
    NeighborhoodRef("شاهد", "shahed", 5),
    # District 6
    NeighborhoodRef("یوسف‌آباد", "yousef-abad", 6, ("یوسف آباد",)),
    NeighborhoodRef("امیرآباد", "amir-abad", 6, ("امیر آباد", "کارگر شمالی")),
    NeighborhoodRef("آرژانتین", "arjantin", 6),
    NeighborhoodRef("گاندی", "gandi", 6),
    NeighborhoodRef("ساعی", "saei", 6),
    NeighborhoodRef("جمال‌زاده", "jamalzadeh", 6, ("جمال زاده",)),
    NeighborhoodRef("فاطمی", "fatemi", 6),
    NeighborhoodRef("بهجت‌آباد", "behjat-abad", 6, ("بهجت آباد",)),
    NeighborhoodRef("ایرانشهر", "iranshahr", 6),
    NeighborhoodRef("ولیعصر", "valiasr", 6),
    NeighborhoodRef("قزل قلعه", "ghezel-ghaleh", 6),
    # District 7
    NeighborhoodRef("عباس‌آباد", "abbas-abad", 7, ("عباس آباد", "بهشتی")),
    NeighborhoodRef("سهروردی", "sohrevardi", 7),
    NeighborhoodRef("سید خندان", "seyyed-khandan", 7),
    NeighborhoodRef("سبلان", "sabalan", 7),
    NeighborhoodRef("نظام‌آباد", "nezam-abad", 7, ("نظام آباد",)),
    NeighborhoodRef("خواجه نصیر", "khajeh-nasir", 7),
    NeighborhoodRef("حشمتیه", "heshmatieh", 7),
    NeighborhoodRef("دبستان", "dabestan", 7),
    NeighborhoodRef("کاظم‌آباد", "kazem-abad", 7),
    # District 8
    NeighborhoodRef("نارمک", "narmak", 8),
    NeighborhoodRef("نارمک جنوبی", "narmak-jonoubi", 8),
    NeighborhoodRef("دردشت", "dardasht", 8),
    NeighborhoodRef("مدائن", "madaen", 8),
    NeighborhoodRef("هفت حوض", "haft-hoz", 8),
    NeighborhoodRef("تهران‌پارس", "tehranpars", 8),
    NeighborhoodRef("فدک", "fadak", 8),
    # District 9
    NeighborhoodRef("مهرآباد جنوبی", "mehr-abad-jonoubi", 9, ("مهرآباد",)),
    NeighborhoodRef("استاد معین", "ostad-moein", 9),
    NeighborhoodRef("شمشیری", "shamshiri", 9),
    NeighborhoodRef("آزادی", "azadi", 9),
    NeighborhoodRef("جی", "jey", 9),
    # District 10
    NeighborhoodRef("سلسبیل", "salsabil", 10),
    NeighborhoodRef("جیحون", "jeyhoun", 10),
    NeighborhoodRef("هاشمی", "hashemi", 10),
    NeighborhoodRef("کارون", "karoon", 10),
    NeighborhoodRef("بریانک", "beryanak", 10),
    NeighborhoodRef("آذربایجان", "azarbaijan", 10),
    NeighborhoodRef("هفت چنار", "haft-chenar", 10),
    # District 11
    NeighborhoodRef("راه‌آهن", "rah-ahan-tehran", 11, ("راه آهن",)),
    NeighborhoodRef("مختاری", "mokhtari", 11),
    NeighborhoodRef("منیریه", "monirieh", 11),
    NeighborhoodRef("جمهوری", "jomhouri", 11),
    NeighborhoodRef("گمرک", "gomrok", 11),
    NeighborhoodRef("امیریه", "amiriyeh", 11),
    NeighborhoodRef("انقلاب", "enghelab", 11),
    NeighborhoodRef("شیخ هادی", "sheikh-hadi", 11),
    NeighborhoodRef("قلمستان", "ghalamestan", 11),
    # District 12
    NeighborhoodRef("بهارستان", "baharestan", 12),
    NeighborhoodRef("فردوسی", "ferdowsi", 12),
    NeighborhoodRef("مولوی", "molavi", 12),
    NeighborhoodRef("بازار", "bazar", 12),
    NeighborhoodRef("سنگلج", "sangelaj", 12),
    NeighborhoodRef("ایران", "iran-mahalleh", 12),
    NeighborhoodRef("دروازه شمیران", "darvazeh-shemiran", 12),
    NeighborhoodRef("پامنار", "pamenar", 12),
    # District 13
    NeighborhoodRef("نیروی هوایی (پیروزی)", "niroo-havayi", 13, ("نیروی هوایی", "نیروهوایی")),
    NeighborhoodRef("پیروزی", "pirouzi", 13),
    NeighborhoodRef("تهران‌نو", "tehran-no", 13, ("تهران نو",)),
    NeighborhoodRef("دماوند", "damavand", 13),
    NeighborhoodRef("حافظیه", "hafezieh", 13),
    # District 14
    NeighborhoodRef("پرستار", "parastar", 14),
    NeighborhoodRef("شکوفه", "shokoofeh", 14),
    NeighborhoodRef("نبرد", "nabard", 14),
    NeighborhoodRef("آهنگ", "ahang", 14),
    NeighborhoodRef("چهارصد دستگاه", "chaharsad-dastgah", 14),
    NeighborhoodRef("صد دستگاه", "sad-dastgah", 14),
    NeighborhoodRef("دولاب", "doolab", 14),
    # District 15
    NeighborhoodRef("افسریه", "afsariyeh", 15),
    NeighborhoodRef("مشیریه", "moshirieh", 15),
    NeighborhoodRef("کیان‌شهر", "kianshahr", 15, ("کیانشهر",)),
    NeighborhoodRef("خاوران", "khavaran", 15),
    NeighborhoodRef("مسعودیه", "masoudieh", 15),
    NeighborhoodRef("اتابک", "atabak", 15),
    # District 16
    NeighborhoodRef("نازی‌آباد", "nazi-abad", 16, ("نازی آباد",)),
    NeighborhoodRef("خزانه", "khazaneh", 16),
    NeighborhoodRef("یاخچی‌آباد", "yakhchi-abad", 16, ("یاخچی آباد",)),
    NeighborhoodRef("جوادیه", "javadieh", 16),
    NeighborhoodRef("علی‌آباد", "ali-abad", 16),
    # District 17
    NeighborhoodRef("آذری", "azari", 17),
    NeighborhoodRef("امامزاده حسن", "emamzadeh-hasan", 17),
    NeighborhoodRef("فلاح", "falah", 17),
    NeighborhoodRef("ابوذر", "abouzar", 17),
    # District 18
    NeighborhoodRef("یافت‌آباد", "yaft-abad", 18, ("یافت آباد",)),
    NeighborhoodRef("تولید دارو", "tolid-daru", 18),
    NeighborhoodRef("شادآباد", "shad-abad", 18, ("شاد آباد",)),
    NeighborhoodRef("ولیعصر جنوبی", "valiasr-jonoubi", 18),
    # District 19
    NeighborhoodRef("خانی‌آباد نو", "khani-abad-no", 19, ("خانی آباد", "خانی آباد نو")),
    NeighborhoodRef("عبدل‌آباد", "abdol-abad", 19, ("عبدل آباد",)),
    NeighborhoodRef("نعمت‌آباد", "nemat-abad", 19, ("نعمت آباد",)),
    NeighborhoodRef("شریعتی جنوبی", "shariati-jonoubi", 19),
    # District 20
    NeighborhoodRef("دولت‌آباد", "dolat-abad", 20, ("دولت آباد",)),
    NeighborhoodRef("شهرری", "shahr-e-rey", 20, ("ری", "شهر ری")),
    NeighborhoodRef("شهادت", "shahadat", 20),
    NeighborhoodRef("جوانمرد قصاب", "javanmard-e-ghassab", 20),
    NeighborhoodRef("عباس‌آباد (شهرری)", "abbasabad-rey", 20, ("عباس آباد (شهرری)", "عباس آباد شهرری")),
    # District 21
    NeighborhoodRef("تهرانسر", "tehransar", 21),
    NeighborhoodRef("شهرک آزادی", "shahrak-e-azadi", 21),
    NeighborhoodRef("چیتگر جنوبی", "chitgar-jonoubi", 21),
    NeighborhoodRef("ویلاشهر", "villashahr", 21),
    NeighborhoodRef("وردآورد", "vardavard", 21),
    # District 22
    NeighborhoodRef("چیتگر", "chitgar", 22, ("دریاچه چیتگر", "دریاچه شهدای خلیج فارس")),
    NeighborhoodRef("آبشار تهران (دریاچه)", "abshar-tehran", 22, ("آبشار تهران",)),
    NeighborhoodRef("دهکده المپیک", "dehkadeh-olampik", 22),
    NeighborhoodRef("شهرک راه‌آهن", "shahrak-e-rah-ahan", 22, ("شهرک راه آهن", "شهرک گلستان", "گلستان (شهرک راه آهن)", "گلستان")),
    NeighborhoodRef("آزادشهر", "azadshahr-tehran", 22),
    NeighborhoodRef("پیکان شهر", "peykan-shahr", 22),
    NeighborhoodRef("زیبادشت", "zibadasht", 22),
)
