"""Generates sanitized, schema-faithful Divar SSR HTML fixtures for deterministic testing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def _build_detail_html(spec: dict[str, Any]) -> str:
    token = spec["token"]
    title = spec["title"]
    neighborhood = spec["neighborhood"]
    slug = spec["slug"]
    published_raw = spec["published_raw"]
    area = spec.get("area", "")
    year = spec.get("year", "")
    rooms = spec.get("rooms", "")
    floor = spec.get("floor", "")
    price_raw = spec.get("price_raw", "")
    price_per_sqm_raw = spec.get("price_per_sqm_raw", "")
    description = spec.get("description", "")
    elevator = spec.get("elevator")
    parking = spec.get("parking")
    storage = spec.get("storage")
    balcony = spec.get("balcony")
    lat = spec.get("lat")
    lon = spec.get("lon")
    geo_type = spec.get("geo_type", "FUZZY")

    group_info_items = []
    if area != "":
        group_info_items.append({"title": "متراژ", "value": area})
    if year != "":
        group_info_items.append({"title": "ساخت", "value": year})
    if rooms != "":
        group_info_items.append({"title": "اتاق", "value": rooms})

    list_data_widgets: list[dict[str, Any]] = [
        {
            "widgetType": "GROUP_INFO_ROW",
            "dto": {
                "widget_type": "GROUP_INFO_ROW",
                "data": {"items": group_info_items},
            },
        }
    ]
    if price_raw:
        list_data_widgets.append(
            {
                "widgetType": "UNEXPANDABLE_ROW",
                "dto": {
                    "widget_type": "UNEXPANDABLE_ROW",
                    "data": {"title": "قیمت کل", "value": price_raw},
                },
            }
        )
    if price_per_sqm_raw:
        list_data_widgets.append(
            {
                "widgetType": "UNEXPANDABLE_ROW",
                "dto": {
                    "widget_type": "UNEXPANDABLE_ROW",
                    "data": {"title": "قیمت هر متر", "value": price_per_sqm_raw},
                },
            }
        )
    if floor:
        list_data_widgets.append(
            {
                "widgetType": "UNEXPANDABLE_ROW",
                "dto": {
                    "widget_type": "UNEXPANDABLE_ROW",
                    "data": {"title": "طبقه", "value": floor},
                },
            }
        )

    feature_items = []
    if elevator is not None:
        feature_items.append({"title": "آسانسور", "available": elevator})
    if parking is not None:
        feature_items.append({"title": "پارکینگ", "available": parking})
    if storage is not None:
        feature_items.append({"title": "انباری", "available": storage})
    if feature_items:
        list_data_widgets.append(
            {
                "widgetType": "GROUP_FEATURE_ROW",
                "dto": {
                    "widget_type": "GROUP_FEATURE_ROW",
                    "data": {"items": feature_items},
                },
            }
        )

    if balcony is not None:
        modal_title = "بالکن" if balcony else "بالکن ندارد"
        list_data_widgets.append(
            {
                "widgetType": "SELECTOR_ROW",
                "dto": {
                    "widget_type": "SELECTOR_ROW",
                    "data": {
                        "title": "سایر ویژگی‌ها و امکانات",
                        "action": {
                            "type": "LOAD_MODAL_PAGE",
                            "payload": {
                                "modal_page": {
                                    "title": "ویژگی‌ها و امکانات",
                                    "widget_list": [
                                        {
                                            "widget_type": "FEATURE_ROW",
                                            "data": {"title": modal_title},
                                        }
                                    ],
                                }
                            },
                        },
                    },
                },
            }
        )

    map_widgets = []
    if lat is not None and lon is not None:
        if geo_type == "EXACT":
            loc = {"type": "EXACT", "exact_data": {"point": {"latitude": lat, "longitude": lon}}}
        else:
            loc = {
                "type": "FUZZY",
                "fuzzy_data": {"point": {"latitude": lat, "longitude": lon}, "radius": 500},
            }
        map_widgets.append(
            {
                "widgetType": "MAP_ROW",
                "dto": {"widget_type": "MAP_ROW", "data": {"location": loc}},
            }
        )

    state = {
        "currentPost": {
            "renderPostSuccess": True,
            "hasSSRUnauthorizedError": False,
            "post": {
                "token": token,
                "city": {"id": "1", "slug": "tehran", "name": "تهران"},
                "webengage": {
                    "cat_1": "real-estate",
                    "cat_2": "residential-sell",
                    "cat_3": "apartment-sell",
                    "category": "apartment-sell",
                    "city": "tehran",
                    "district": slug,
                    "price": spec.get("webengage_price", 0),
                },
                "seo": {
                    "webInfo": {
                        "title": title,
                        "district_persian": neighborhood,
                        "city_persian": "تهران",
                        "category_slug_persian": "فروش آپارتمان",
                    },
                    "unavailableAfter": "2026-12-25T12:00:00",
                },
                "sections": {
                    "TITLE": [
                        {
                            "widgetType": "LEGEND_TITLE_ROW",
                            "dto": {"widget_type": "LEGEND_TITLE_ROW", "data": {"title": title}},
                        },
                        {
                            "widgetType": "EXPANDABLE_SECTION",
                            "dto": {
                                "widget_type": "EXPANDABLE_SECTION",
                                "data": {
                                    "title": "در تهران",
                                    "widget_list": [
                                        {
                                            "widget_type": "DESCRIPTION_ROW",
                                            "data": {"text": published_raw},
                                        }
                                    ],
                                },
                            },
                        },
                    ],
                    "DESCRIPTION": [
                        {
                            "widgetType": "DESCRIPTION_ROW",
                            "dto": {
                                "widget_type": "DESCRIPTION_ROW",
                                "data": {"text": description},
                            },
                        }
                    ],
                    "LIST_DATA": list_data_widgets,
                    "MAP": map_widgets,
                },
            },
        }
    }

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "Apartment",
            "name": title,
            "url": f"https://divar.ir/v/{token}",
            "web_info": {
                "title": title,
                "city_persian": "تهران",
                "district_persian": neighborhood,
                "category_slug_persian": "فروش آپارتمان",
            },
        }
    ]
    return (
        '<!doctype html><html lang="fa-IR" dir="rtl"><head><meta charset="utf-8">'
        f"<title>{title} | دیوار</title>"
        f"<script>window.__PRELOADED_STATE__ = {json.dumps(state, ensure_ascii=False)};</script>"
        f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>'
        "</head><body></body></html>"
    )


def _build_browse_html(specs: list[dict[str, Any]], has_more: bool, empty_shell: bool = False) -> str:
    if empty_shell:
        state = {
            "nb": {
                "listWidgets": [],
                "seoDetails": {"title": None},
                "pagination": None,
                "hasSSRUnauthorizedError": False,
            }
        }
        return (
            '<!doctype html><html lang="fa-IR" dir="rtl"><head><meta charset="utf-8">'
            f"<script>window.__PRELOADED_STATE__ = {json.dumps(state, ensure_ascii=False)};</script>"
            "</head><body></body></html>"
        )

    tokens = [s["token"] for s in specs]
    ld_apartments = []
    for s in specs:
        entry: dict[str, Any] = {
            "@context": "https://schema.org",
            "@type": "Apartment",
            "name": s["title"],
            "url": f"https://divar.ir/v/{s['token']}",
            "web_info": {
                "title": s["title"],
                "city_persian": "تهران",
                "district_persian": s["neighborhood"],
                "category_slug_persian": "فروش آپارتمان",
            },
        }
        if s.get("area"):
            entry["floorSize"] = {"@type": "QuantitativeValue", "value": s["area"], "unitCode": "MTK"}
        if s.get("rooms"):
            entry["numberOfRooms"] = s["rooms"]
        if s.get("lat") is not None and s.get("lon") is not None:
            entry["geo"] = {
                "@type": "GeoCoordinates",
                "latitude": str(s["lat"]),
                "longitude": str(s["lon"]),
            }
        ld_apartments.append(entry)

    state = {
        "nb": {
            "hasSSRUnauthorizedError": False,
            "seoDetails": {"title": "خرید و فروش آپارتمان در تهران | دیوار"},
            "pagination": {"hasMore": has_more, "data": {"page": 1}},
            "listWidgets": [
                {
                    "widgetType": "POST_ROW",
                    "dto": {"widget_type": "POST_ROW", "data": {"token": s["token"], "title": s["title"]}},
                    "actionLog": {"server_side_info": {"info": {"tokens": tokens}}},
                }
                for s in specs
            ],
        }
    }
    return (
        '<!doctype html><html lang="fa-IR" dir="rtl"><head><meta charset="utf-8">'
        '<meta name="robots" content="INDEX,FOLLOW">'
        f"<script>window.__PRELOADED_STATE__ = {json.dumps(state, ensure_ascii=False)};</script>"
        '<script type="application/ld+json">{"@type":"BreadcrumbList"}</script>'
        '<script type="application/ld+json">{"@type":"WebSite"}</script>'
        f'<script type="application/ld+json">{json.dumps(ld_apartments, ensure_ascii=False)}</script>'
        "</head><body></body></html>"
    )


SPECS: list[dict[str, Any]] = [
    {
        "token": "fixTok01",
        "title": "۱۴۵ متر ۳ خواب نیاوران فول امکانات",
        "neighborhood": "نیاوران",
        "slug": "niavaran",
        "published_raw": "انتشار آگهی: ۱ آذر ۱۴۰۵، ۱۰:۱۵\nآخرین به‌روزرسانی: ۶ آذر ۱۴۰۵، ۰۹:۰۰",
        "area": "۱۴۵",
        "year": "۱۴۰۲",
        "rooms": "۳",
        "floor": "۴ از ۶",
        "price_raw": "\u200f۲۹,۰۰۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "\u200f۲۰۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 29000000000,
        "elevator": True,
        "parking": True,
        "storage": True,
        "balcony": True,
        "lat": 35.8174,
        "lon": 51.4692,
        "description": "واحد خوش نقشه با نور عالی و لابی مجلل در نیاوران.",
    },
    {
        "token": "fixTok02",
        "title": "۱۱۰ متر دو خوابه سعادت آباد",
        "neighborhood": "سعادت‌آباد",
        "slug": "saadat-abad",
        "published_raw": "انتشار آگهی: ۲ آذر ۱۴۰۵، ۱۱:۳۰",
        "area": "۱۱۰",
        "year": "۱۳۹۹",
        "rooms": "۲",
        "floor": "۳ از ۵",
        "price_raw": "\u200f۱۸,۷۰۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "\u200f۱۷۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 18700000000,
        "elevator": True,
        "parking": True,
        "storage": True,
        "balcony": False,
        "lat": 35.7819,
        "lon": 51.3765,
        "description": "بازسازی کامل، دسترسی عالی. تماس ۰۹۱۲۱۲۳۴۵۶۷ یا 02188776655 برای بازدید.",
    },
    {
        "token": "fixTok03",
        "title": "۸۵ متر دو خواب تهرانپارس غربی",
        "neighborhood": "تهرانپارس غربی",
        "slug": "tehranpars-gharbi",
        "published_raw": "انتشار آگهی: ۳ آذر ۱۴۰۵، ۱۴:۰۰",
        "area": "۸۵",
        "year": "۱۳۹۵",
        "rooms": "۲",
        "floor": "۲",
        "price_raw": "\u200f۹۳,۵۰۰,۰۰۰,۰۰۰ ریال",
        "price_per_sqm_raw": "\u200f۱,۱۰۰,۰۰۰,۰۰۰ ریال",
        "webengage_price": 9350000000,
        "elevator": True,
        "parking": True,
        "storage": False,
        "lat": 35.7367,
        "lon": 51.5298,
        "description": "آپارتمان شیک نزدیک مترو با قیمت به ریال ثبت شده است.",
    },
    {
        "token": "fixTok04",
        "title": "۹۸ متر دو خواب يوسف‌آباد همكف",
        "neighborhood": "يوسف‌آباد",
        "slug": "yousef-abad",
        "published_raw": "انتشار آگهی: ۴ آذر ۱۴۰۵، ۱۶:۴۵",
        "area": "۹۸",
        "year": "۱۳۹۶",
        "rooms": "دو",
        "floor": "همکف",
        "price_raw": "۱۴.۷ میلیارد تومان",
        "price_per_sqm_raw": "۱۵۰ میلیون تومان",
        "webengage_price": 14700000000,
        "elevator": False,
        "parking": True,
        "storage": True,
        "balcony": True,
        "lat": 35.7294,
        "lon": 51.4048,
        "description": "واحد آرام با حیاط خلوت اختصاصی در یوسف آباد.",
    },
    {
        "token": "fixTok05",
        "title": "۷۵ متر نارمک بدون ذکر واحد قیمت",
        "neighborhood": "نارمک",
        "slug": "narmak",
        "published_raw": "انتشار آگهی: ۴ آذر ۱۴۰۵، ۱۸:۲۰",
        "area": "۷۵",
        "year": "۱۳۹۲",
        "rooms": "۲",
        "floor": "۱ از ۴",
        "price_raw": "۸,۵۰۰,۰۰۰,۰۰۰",
        "webengage_price": 0,
        "elevator": False,
        "parking": True,
        "storage": True,
        "lat": 35.7335,
        "lon": 51.4910,
        "description": "دو خواب خوش چیدمان در میدان نبوت.",
    },
    {
        "token": "fixTok06",
        "title": "۱۰۵ متر پونک قیمت توافقی",
        "neighborhood": "پونک",
        "slug": "poonak",
        "published_raw": "انتشار آگهی: ۵ آذر ۱۴۰۵، ۰۹:۱۰",
        "area": "۱۰۵",
        "year": "۱۴۰۰",
        "rooms": "۲",
        "floor": "۳ از ۵",
        "price_raw": "توافقی",
        "webengage_price": 0,
        "elevator": True,
        "parking": True,
        "storage": True,
        "lat": 35.7641,
        "lon": 51.3315,
        "description": "آپارتمان نوساز در پونک، فروش فوری.",
    },
    {
        "token": "fixTok07",
        "title": "واحد آزمایشی با متراژ نامعتبر راه آهن",
        "neighborhood": "راه آهن",
        "slug": "rah-ahan-tehran",
        "published_raw": "انتشار آگهی: ۵ آذر ۱۴۰۵، ۱۱:۰۰",
        "area": "۵",
        "year": "۱۳۹۰",
        "rooms": "۱",
        "floor": "۱ از ۳",
        "price_raw": "۵۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 50000000,
        "elevator": False,
        "parking": False,
        "storage": False,
        "lat": 35.6621,
        "lon": 51.4013,
        "description": "رکورد دارای متراژ و قیمت مشکوک جهت تست کیفیت.",
    },
    {
        "token": "fixTok08",
        "title": "۱۰۰ متر الهیه پنت‌هاوس کلکسیونی",
        "neighborhood": "الهیه",
        "slug": "elahieh",
        "published_raw": "انتشار آگهی: ۵ آذر ۱۴۰۵، ۱۲:۴۰",
        "area": "۱۰۰",
        "year": "۱۴۰۴",
        "rooms": "۲",
        "floor": "۶ از ۶",
        "price_raw": "۱۸۰,۰۰۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "۱,۸۰۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 180000000000,
        "elevator": True,
        "parking": True,
        "storage": True,
        "balcony": True,
        "lat": 35.7920,
        "lon": 51.4281,
        "description": "ملک لوکس با قیمت خارج از بازه نرمال جهت تست تشخیص پرت.",
    },
    {
        "token": "fixTok09",
        "title": "۱۴۵ متر ۳ خواب نیاوران (آگهی تکراری)",
        "neighborhood": "نیاوران",
        "slug": "niavaran",
        "published_raw": "انتشار آگهی: ۶ آذر ۱۴۰۵، ۰۸:۳۰",
        "area": "۱۴۵",
        "year": "۱۴۰۲",
        "rooms": "۳",
        "floor": "۴ از ۶",
        "price_raw": "۲۹,۰۰۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "۲۰۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 29000000000,
        "elevator": True,
        "parking": True,
        "storage": True,
        "balcony": True,
        "lat": 35.8174,
        "lon": 51.4692,
        "description": "آگهی تکراری با مشخصات و قیمت کاملاً یکسان در نیاوران.",
    },
    {
        "token": "fixTok10",
        "title": "۱۳۰ متر ۳ خوابه ونک",
        "neighborhood": "ونک",
        "slug": "vanak",
        "published_raw": "انتشار آگهی: ۶ آذر ۱۴۰۵، ۱۰:۰۰",
        "area": "۱۳۰",
        "year": "۱۴۰۱",
        "rooms": "۳",
        "floor": "۵ از ۶",
        "price_raw": "۲۳,۴۰۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "۱۸۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 23400000000,
        "elevator": True,
        "parking": True,
        "storage": True,
        "balcony": True,
        "lat": 35.7575,
        "lon": 51.4102,
        "description": "دسترسی سریع به بزرگراه همت و حقانی.",
    },
    {
        "token": "fixTok11",
        "title": "۹۲ متر ۲ خوابه چیتگر برج",
        "neighborhood": "چیتگر",
        "slug": "chitgar",
        "published_raw": "انتشار آگهی: ۶ آذر ۱۴۰۵، ۱۳:۱۵",
        "area": "۹۲",
        "year": "۱۴۰۳",
        "rooms": "۲",
        "floor": "۸ از ۱۸",
        "price_raw": "۸,۲۸۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "۹۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 8280000000,
        "elevator": True,
        "parking": True,
        "storage": True,
        "balcony": True,
        "lat": 35.7478,
        "lon": 51.2094,
        "geo_type": "EXACT",
        "description": "چشم‌انداز دریاچه چیتگر، برج هوشمند.",
    },
    {
        "token": "fixTok12",
        "title": "۶۵ متر قدیمی ساخت",
        "neighborhood": "محله نمونه ناشناخته",
        "slug": "unknown-sample-area",
        "published_raw": "انتشار آگهی: ۶ آذر ۱۴۰۵، ۱۴:۰۰",
        "area": "۶۵",
        "year": "قبل از ۱۳۷۰",
        "rooms": "",
        "floor": "۲",
        "price_raw": "۶,۵۰۰,۰۰۰,۰۰۰ تومان",
        "price_per_sqm_raw": "۱۰۰,۰۰۰,۰۰۰ تومان",
        "webengage_price": 6500000000,
        "elevator": False,
        "parking": False,
        "storage": True,
        "description": "ملک بازسازی شده با مشخصات ناقص برای تست کیفیت.",
    },
]


def main() -> None:
    v1_dir = FIXTURE_ROOT / "divar_ssr"
    (v1_dir / "details").mkdir(parents=True, exist_ok=True)
    (v1_dir / "browse_page_1.html").write_text(
        _build_browse_html(SPECS[:8], has_more=True), encoding="utf-8"
    )
    (v1_dir / "browse_page_2.html").write_text(
        _build_browse_html(SPECS[8:], has_more=True), encoding="utf-8"
    )
    (v1_dir / "browse_page_3.html").write_text(
        _build_browse_html([], has_more=False, empty_shell=True), encoding="utf-8"
    )
    for spec in SPECS:
        (v1_dir / "details" / f"{spec['token']}.html").write_text(
            _build_detail_html(spec), encoding="utf-8"
        )

    # v2 fixture updates price and floor/balcony on fixTok01 to verify historical snapshots
    v2_dir = FIXTURE_ROOT / "divar_ssr_v2"
    (v2_dir / "details").mkdir(parents=True, exist_ok=True)
    updated_tok1 = dict(SPECS[0])
    updated_tok1["price_raw"] = "\u200f۳۰,۴۵۰,۰۰۰,۰۰۰ تومان"
    updated_tok1["price_per_sqm_raw"] = "\u200f۲۱۰,۰۰۰,۰۰۰ تومان"
    updated_tok1["webengage_price"] = 30450000000
    updated_tok1["rooms"] = "۴"
    updated_tok1["published_raw"] = "انتشار آگهی: ۶ آذر ۱۴۰۵، ۱۵:۰۰"

    v2_specs = [updated_tok1, SPECS[1]]
    (v2_dir / "browse_page_1.html").write_text(
        _build_browse_html(v2_specs, has_more=False), encoding="utf-8"
    )
    for spec in v2_specs:
        (v2_dir / "details" / f"{spec['token']}.html").write_text(
            _build_detail_html(spec), encoding="utf-8"
        )

    print(f"Generated {len(SPECS)} v1 fixtures and {len(v2_specs)} v2 snapshot fixtures.")


if __name__ == "__main__":
    main()
