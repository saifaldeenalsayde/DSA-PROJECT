import json
import math
from pathlib import Path

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def main(
    locations_path: str = "data/processed/locations.json",
    landmarks_path: str = "data/processed/landmarks.json",
) -> None:
    locations = json.loads(Path(locations_path).read_text(encoding="utf-8"))
    landmarks = [
        {"id": 1, "name": "Seven Stars Mall", "name_ar": "سفن ستارز مول - التجمع الخامس", "category": "mall", "lat": 30.0048, "lon": 31.4252},
        {"id": 2, "name": "Silver Star Mall", "name_ar": "سيلفر ستار مول", "category": "mall", "lat": 30.0029, "lon": 31.4239},
        {"id": 3, "name": "Asmak Bahary Restaurant", "name_ar": "مطعم أسماك بحري - التجمع", "category": "restaurant", "lat": 30.0038, "lon": 31.4245},
        {"id": 4, "name": "Gad Restaurant - Fifth Settlement", "name_ar": "مطعم جاد - التجمع الخامس", "category": "restaurant", "lat": 30.0032, "lon": 31.4241},
        {"id": 5, "name": "El Hamd Mosque - Fifth Settlement", "name_ar": "مسجد الحمد - التجمع الخامس", "category": "landmark", "lat": 30.0065, "lon": 31.4228},
        {"id": 6, "name": "Customer Home #1 - Gaafar Al Sadeq", "name_ar": "منزل عميل #1 - شارع جعفر الصادق", "category": "home", "lat": 30.00296, "lon": 31.41024},
        {"id": 7, "name": "Customer Home #2 - Al Motnby St", "name_ar": "منزل عميل #2 - شارع المتنبي", "category": "home", "lat": 30.00202, "lon": 31.40974},
        {"id": 8, "name": "Customer Home #3 - Ibn Al Magdy St", "name_ar": "منزل عميل #3 - شارع ابن المجدي", "category": "home", "lat": 29.996639, "lon": 31.419406},
        {"id": 9, "name": "Customer Home #4 - Al Nobari St", "name_ar": "منزل عميل #4 - شارع النوبري", "category": "home", "lat": 30.00092, "lon": 31.41211},
        {"id": 10, "name": "Customer Home #5 - Sibawayh Elmasry", "name_ar": "منزل عميل #5 - شارع سيبويه المصري", "category": "home", "lat": 30.003309, "lon": 31.413725},
        {"id": 11, "name": "Customer Home #6 - Al Kateb St", "name_ar": "منزل عميل #6 - شارع عبد الحميد الكاتب", "category": "home", "lat": 30.003445, "lon": 31.418354},
        {"id": 12, "name": "Customer Home #7 - South Villa 12", "name_ar": "منزل عميل #7 - فيلا 12 جنوب", "category": "home", "lat": 29.99568, "lon": 31.41272},
        {"id": 13, "name": "Customer Home #8 - South Villa 18", "name_ar": "منزل عميل #8 - فيلا 18 جنوب", "category": "home", "lat": 29.99621, "lon": 31.41819},
        {"id": 14, "name": "Customer Home #9 - Al Ferdous St", "name_ar": "منزل عميل #9 - شارع الفردوس", "category": "home", "lat": 29.99695, "lon": 31.42022},
        {"id": 15, "name": "Customer Home #10 - Al Yasmin St", "name_ar": "منزل عميل #10 - شارع الياسمين", "category": "home", "lat": 29.99701, "lon": 31.41168},
        {"id": 16, "name": "Customer Home #11 - Al Narges St", "name_ar": "منزل عميل #11 - شارع النرجس", "category": "home", "lat": 29.99752, "lon": 31.41691},
        {"id": 17, "name": "Customer Home #12 - West Gate Villa 4", "name_ar": "منزل عميل #12 - فيلا 4 البوابة الغربية", "category": "home", "lat": 29.99821, "lon": 31.41008},
        {"id": 18, "name": "Customer Home #13 - Al Rehab St", "name_ar": "منزل عميل #13 - شارع الرحاب", "category": "home", "lat": 29.99818, "lon": 31.41355},
        {"id": 19, "name": "Customer Home #14 - Building 14B", "name_ar": "منزل عميل #14 - عمارة 14ب", "category": "home", "lat": 29.99878, "lon": 31.41862},
        {"id": 20, "name": "Customer Home #15 - East Compound Villa 9", "name_ar": "منزل عميل #15 - فيلا 9 الكمبوند الشرقي", "category": "home", "lat": 29.99912, "lon": 31.42165},
        {"id": 21, "name": "Customer Home #16 - Central Park Apt 5", "name_ar": "منزل عميل #16 - شقة 5 الحديقة المركزية", "category": "home", "lat": 30.00014, "lon": 31.41562},
        {"id": 22, "name": "Customer Home #17 - Central Villa 15", "name_ar": "منزل عميل #17 - فيلا 15 المركز", "category": "home", "lat": 30.00041, "lon": 31.41521},
        {"id": 23, "name": "Customer Home #18 - West Villa 21", "name_ar": "منزل عميل #18 - فيلا 21 غرب", "category": "home", "lat": 30.00112, "lon": 31.40881},
        {"id": 24, "name": "Customer Home #19 - Building 22A", "name_ar": "منزل عميل #19 - عمارة 22أ", "category": "home", "lat": 30.00166, "lon": 31.41586},
        {"id": 25, "name": "Customer Home #20 - East Garden Villa 3", "name_ar": "منزل عميل #20 - فيلا 3 الحديقة الشرقية", "category": "home", "lat": 30.00291, "lon": 31.41926},
        {"id": 26, "name": "Customer Home #21 - North Villa 7", "name_ar": "منزل عميل #21 - فيلا 7 شمال", "category": "home", "lat": 30.00409, "lon": 31.41234},
        {"id": 27, "name": "Customer Home #22 - North Terrace Apt 11", "name_ar": "منزل عميل #22 - شقة 11 التراس الشمالي", "category": "home", "lat": 30.00481, "lon": 31.41722},
        {"id": 28, "name": "Customer Home #23 - North Gate Villa 1", "name_ar": "منزل عميل #23 - فيلا 1 البوابة الشمالية", "category": "home", "lat": 30.00634, "lon": 31.41466},
        {"id": 29, "name": "Customer Home #24 - Al Zahraa St", "name_ar": "منزل عميل #24 - شارع الزهراء", "category": "home", "lat": 29.99648, "lon": 31.41325},
        {"id": 30, "name": "Customer Home #25 - South Square Villa 6", "name_ar": "منزل عميل #25 - فيلا 6 المربع الجنوبي", "category": "home", "lat": 29.99722, "lon": 31.41545},
        {"id": 31, "name": "Customer Home #26 - Al Salam St", "name_ar": "منزل عميل #26 - شارع السلام", "category": "home", "lat": 29.99855, "lon": 31.41138},
        {"id": 32, "name": "Customer Home #27 - Building 9C", "name_ar": "منزل عميل #27 - عمارة 9ج", "category": "home", "lat": 29.99924, "lon": 31.41742},
        {"id": 33, "name": "Customer Home #28 - Al Orouba St", "name_ar": "منزل عميل #28 - شارع العروبة", "category": "home", "lat": 29.99982, "lon": 31.41289},
        {"id": 34, "name": "Customer Home #29 - Garden View Villa 14", "name_ar": "منزل عميل #29 - فيلا 14 مطلة على الحديقة", "category": "home", "lat": 30.00048, "lon": 31.41838},
        {"id": 35, "name": "Customer Home #30 - Al Andalus St", "name_ar": "منزل عميل #30 - شارع الأندلس", "category": "home", "lat": 30.00122, "lon": 31.41258},
        {"id": 36, "name": "Customer Home #31 - Building 18A", "name_ar": "منزل عميل #31 - عمارة 18أ", "category": "home", "lat": 30.00192, "lon": 31.41895},
        {"id": 37, "name": "Customer Home #32 - West Lane Villa 19", "name_ar": "منزل عميل #32 - فيلا 19 الممر الغربي", "category": "home", "lat": 30.00268, "lon": 31.41072},
        {"id": 38, "name": "Customer Home #33 - Al Maadi St", "name_ar": "منزل عميل #33 - شارع المعادي", "category": "home", "lat": 30.00352, "lon": 31.41582},
        {"id": 39, "name": "Customer Home #34 - North Boulevard Villa 2", "name_ar": "منزل عميل #34 - فيلا 2 المحور الشمالي", "category": "home", "lat": 30.00442, "lon": 31.41492},
        {"id": 40, "name": "Customer Home #35 - Building 27B", "name_ar": "منزل عميل #35 - عمارة 27ب", "category": "home", "lat": 30.00524, "lon": 31.41688},
        {"id": 41, "name": "Customer Home #36 - South East Villa 11", "name_ar": "منزل عميل #36 - فيلا 11 جنوب شرق", "category": "home", "lat": 29.99752, "lon": 31.42042},
        {"id": 42, "name": "Customer Home #37 - Mid West Apt 8", "name_ar": "منزل عميل #37 - شقة 8 غرب وسط", "category": "home", "lat": 30.00084, "lon": 31.41338},
        {"id": 43, "name": "Customer Home #38 - East Avenue Villa 16", "name_ar": "منزل عميل #38 - فيلا 16 الشارع الشرقي", "category": "home", "lat": 30.00238, "lon": 31.41738},
        {"id": 44, "name": "Customer Home #39 - Upper West Villa 5", "name_ar": "منزل عميل #39 - فيلا 5 شمال غرب", "category": "home", "lat": 30.00378, "lon": 31.41142},
        {"id": 45, "name": "Customer Home #40 - Upper Center Apt 3", "name_ar": "منزل عميل #40 - شقة 3 شمال وسط", "category": "home", "lat": 30.00508, "lon": 31.41472},
        {"id": 46, "name": "Customer Home #41 - Upper Mid-North St Villa 1", "name_ar": "منزل عميل #41 - فيلا 1 الشارع الشمالي الأوسط", "category": "home", "lat": 30.00215, "lon": 31.41655},
        {"id": 47, "name": "Customer Home #42 - Upper Mid-North St Villa 2", "name_ar": "منزل عميل #42 - فيلا 2 الشارع الشمالي الأوسط", "category": "home", "lat": 30.00255, "lon": 31.41695},
        {"id": 48, "name": "Customer Home #43 - East Corridor North Villa 1", "name_ar": "منزل عميل #43 - فيلا 1 الممر الشرقي العلوي", "category": "home", "lat": 30.00224, "lon": 31.41979},
        {"id": 49, "name": "Customer Home #44 - East Corridor North Villa 2", "name_ar": "منزل عميل #44 - فيلا 2 الممر الشرقي العلوي", "category": "home", "lat": 30.00115, "lon": 31.42070},
        {"id": 50, "name": "Customer Home #45 - East Corridor North Villa 3", "name_ar": "منزل عميل #45 - فيلا 3 الممر الشرقي العلوي", "category": "home", "lat": 30.00045, "lon": 31.42145},
        {"id": 51, "name": "Customer Home #46 - East Corridor South Villa 1", "name_ar": "منزل عميل #46 - فيلا 1 الممر الشرقي السفلي", "category": "home", "lat": 29.99945, "lon": 31.41975},
        {"id": 52, "name": "Customer Home #47 - East Corridor South Villa 2", "name_ar": "منزل عميل #47 - فيلا 2 الممر الشرقي السفلي", "category": "home", "lat": 29.99915, "lon": 31.42055},
        {"id": 53, "name": "Customer Home #48 - South West Long Road Villa 1", "name_ar": "منزل عميل #48 - فيلا 1 الطريق الجنوبي الغربي", "category": "home", "lat": 29.99985, "lon": 31.41194},
        {"id": 54, "name": "Customer Home #49 - South West Long Road Villa 2", "name_ar": "منزل عميل #49 - فيلا 2 الطريق الجنوبي الغربي", "category": "home", "lat": 29.99915, "lon": 31.41125},
        {"id": 55, "name": "Customer Home #50 - South West Long Road Villa 3", "name_ar": "منزل عميل #50 - فيلا 3 الطريق الجنوبي الغربي", "category": "home", "lat": 29.99865, "lon": 31.41185},
        {"id": 56, "name": "Customer Home #51 - South Avenue House 8", "name_ar": "منزل عميل #51 - بيت 8 وسط الشارع الجنوبي", "category": "home", "lat": 29.99815, "lon": 31.41595},
        {"id": 57, "name": "Al-Rahman Mosque - North Fifth Settlement", "name_ar": "مسجد الرحمن - شمال التجمع الخامس", "category": "mosque", "lat": 30.0053, "lon": 31.4158},
        {"id": 58, "name": "New Cairo International School", "name_ar": "مدرسة القاهرة الجديدة الدولية", "category": "school", "lat": 30.0036, "lon": 31.4145},
        {"id": 59, "name": "Fifth Settlement Medical Center", "name_ar": "المركز الطبي بالتجمع الخامس", "category": "hospital", "lat": 30.0035, "lon": 31.4117},
        {"id": 60, "name": "El Ezaby Pharmacy - West District", "name_ar": "صيدلية العزبي - الحي الغربي", "category": "pharmacy", "lat": 30.0016, "lon": 31.4099},
        {"id": 61, "name": "CIB Bank - Fifth Settlement Branch", "name_ar": "بنك CIB - فرع التجمع الخامس", "category": "bank", "lat": 30.0007, "lon": 31.4127},
        {"id": 62, "name": "Central Park - District 5", "name_ar": "الحديقة المركزية - الحي الخامس", "category": "park", "lat": 30.0008, "lon": 31.4155},
        {"id": 63, "name": "TotalEnergies Gas Station", "name_ar": "محطة بنزين توتال إنرجيز", "category": "gas_station", "lat": 29.9978, "lon": 31.4112},
        {"id": 64, "name": "Al-Nour Mosque - South District", "name_ar": "مسجد النور - الحي الجنوبي", "category": "mosque", "lat": 29.9969, "lon": 31.4144},
        {"id": 65, "name": "Metro Supermarket - Fifth Settlement", "name_ar": "مترو ماركت - التجمع الخامس", "category": "supermarket", "lat": 29.9970, "lon": 31.4183},
        {"id": 66, "name": "Fifth Settlement Sports Club", "name_ar": "نادي التجمع الخامس الرياضي", "category": "club", "lat": 29.9990, "lon": 31.4181},
        {"id": 67, "name": "Cilantro Cafe - East Avenue", "name_ar": "سيلانترو كافيه - الشارع الشرقي", "category": "cafe", "lat": 30.0013, "lon": 31.4192},
        {"id": 68, "name": "Seoudi Market - Tagamoa", "name_ar": "سعودي ماركت - التجمع", "category": "supermarket", "lat": 30.0031, "lon": 31.4181},
    ]
    for place in landmarks:
        best_id = None
        best_dist = float("inf")
        for node in locations:
            dist = haversine_m(place["lat"], place["lon"], node["lat"], node["lon"])
            if dist < best_dist:
                best_dist = dist
                best_id = node["id"]
        place["nearest_node_id"] = best_id
        place["snap_distance_m"] = round(best_dist, 2)
        print(f"{place['name']} -> Node {best_id} ({place['snap_distance_m']} m)")
    Path(landmarks_path).write_text(
        json.dumps(landmarks, indent=2, ensure_ascii=False), encoding="utf-8"
    )

if __name__ == "__main__":
    main()