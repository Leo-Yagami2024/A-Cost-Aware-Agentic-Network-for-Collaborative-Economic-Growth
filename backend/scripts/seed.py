import argparse
import json
import random
from pathlib import Path
from faker import Faker

from app.database import Base, SessionLocal, engine
from app.models.entities import (
    AgentMandate,
    Attribute,
    Campaign,
    DemandEvent,
    Edge,
    Entity,
    InventoryItem,
    Negotiation,
    Notification,
    Post,
    ReachMetric,
    ReferralCode,
    UserAccount,
)
from app.utils.auth import hash_password

# Pune Kothrud / Baner centroid
BASE_LAT = 18.5280
BASE_LNG = 73.7980

GROUND_TRUTH_PATH = Path(__file__).resolve().parents[2] / "data" / "ground_truth.json"


def _jitter_coords() -> tuple[float, float]:
    # ~2km jitter in Pune
    return (
        round(BASE_LAT + random.uniform(-0.018, 0.018), 6),
        round(BASE_LNG + random.uniform(-0.018, 0.018), 6),
    )


BUSINESS_SPECS = [
    # 5 bakeries (bakery #5 will be left with 0 edges for cold-start)
    ("Kothrud Crumb & Cake Studio", "bakery", "mid", "Home-grown artisan bakery in Kothrud crafting custom celebration cakes, eggless pastries, and festive dessert hampers. Looking to supply local cafes and partner with event planners for weekend orders.", ["celebrations", "gifting", "desserts"], ["pune_families", "young_adults"]),
    ("Baner Butter & Whisk", "bakery", "premium", "Boutique sourdough and French patisserie serving Baner residents with croissants, tarts, and bespoke wedding cakes. Seeking specialty dairy and eco-friendly cake boxes.", ["artisan_bread", "celebrations", "brunch"], ["urban_foodies", "pune_families"]),
    ("Karve Nagar Bakehouse", "bakery", "budget", "Neighborhood bakery producing daily tea-time cakes, puffs, and cookies for students and office-goers near Karve Statue. Interested in bulk flour procurement and cafe distribution.", ["daily_treats", "snacks", "tea_time"], ["college_students", "office_goers"]),
    ("Pashan Velvet Patisserie", "bakery", "mid", "Specialty dessert kitchen focused on chocolate truffles, cheesecakes, and corporate gift boxes. Open to local creator tastings and food photography.", ["gifting", "corporate_events", "desserts"], ["young_adults", "corporate_teams"]),
    ("Aundh Sugar & Spice Bakes", "bakery", "mid", "Newly launched home bakery offering customized theme cakes, brownies, and healthy millet cookies. Seeking first cafe stockists and local visibility.", ["celebrations", "healthy_snacks", "gifting"], ["pune_families", "young_adults"]),

    # 5 cafes
    ("Banyan Brew Coffee House", "cafe", "mid", "Cozy specialty coffee shop in Kothrud known for pour-overs, cold brews, and remote-work seating. Always looking for fresh artisan pastries and local micro-influencers.", ["coffee", "remote_work", "brunch"], ["college_students", "young_adults"]),
    ("Baner Roast & Crumb", "cafe", "premium", "Modern espresso bar and all-day breakfast spot on Baner High Street. Sources single-origin beans and pairs them with fresh bakery croissants.", ["coffee", "brunch", "socializing"], ["urban_foodies", "office_goers"]),
    ("Paud Road Chai & Toast", "cafe", "budget", "Student-friendly hangout serving filter coffee, masala chai, and grilled sandwiches. Needs reliable snack suppliers and affordable packaging.", ["tea_time", "snacks", "budget_dining"], ["college_students", "young_adults"]),
    ("Sus Road Garden Cafe", "cafe", "mid", "Open-air courtyard cafe hosting weekend acoustic nights and community meetups. Partners with florists and local photographers for event coverage.", ["community_events", "coffee", "weekend_hangout"], ["young_adults", "pune_families"]),
    ("Bavdhan Book & Bean", "cafe", "mid", "Quiet reading cafe with artisanal teas, cold coffee, and healthy snack bowls. Looking for millet cookies and wellness community collaborations.", ["reading", "coffee", "healthy_snacks"], ["young_adults", "office_goers"]),

    # 4 restaurants
    ("Sahyadri Spice Kitchen", "restaurant", "mid", "Authentic Maharashtrian and North Indian family restaurant in Kothrud. High weekend dine-in volume with growing takeaway demand.", ["family_dining", "takeaway", "dinner"], ["pune_families", "office_goers"]),
    ("Baner Bistro & Grill", "restaurant", "premium", "Contemporary continental bistro hosting corporate lunches and birthday dinners. Requires fresh produce, gourmet desserts, and event decor partners.", ["celebrations", "corporate_events", "fine_dining"], ["urban_foodies", "corporate_teams"]),
    ("Deccan Tiffin & Thali", "restaurant", "budget", "Fast-casual thali restaurant serving homestyle meals to students and IT commuters. Focused on lowering vegetable and packaging costs.", ["daily_meals", "budget_dining", "takeaway"], ["college_students", "office_goers"]),
    ("Wakad Courtyard Kitchen", "restaurant", "mid", "Newly opened casual dining spot serving fusion bowls and wood-fired pizzas. Seeking delivery partners and local food creator reels.", ["weekend_hangout", "dinner", "takeaway"], ["young_adults", "pune_families"]),

    # 3 fitness coaches / gyms
    ("IronPulse Functional Studio", "fitness_coach", "mid", "Strength and conditioning studio in Baner offering small-group HIIT and mobility coaching. Clients frequently ask for high-protein meal plans and recovery physio.", ["fitness", "weight_loss", "strength"], ["young_adults", "office_goers"]),
    ("Kothrud Core & Yoga Collective", "fitness_coach", "mid", "Holistic fitness and yoga coaching center focusing on posture, stamina, and sustainable fat loss for working professionals.", ["wellness", "fitness", "stress_relief"], ["office_goers", "pune_families"]),
    ("Aarogya Transformation Lab", "fitness_coach", "premium", "1-on-1 personal training and athletic conditioning studio. Actively refers clients to nutrition meal-prep kitchens and sports physiotherapists.", ["fitness", "rehab", "athletic_training"], ["urban_foodies", "young_adults"]),

    # 3 meal-prep
    ("MacroBox Pune Meal Prep", "meal_prep", "mid", "Fresh macro-counted lunch and dinner subscriptions delivered across Kothrud and Baner. Sources farm produce daily and partners with fitness studios.", ["healthy_meals", "weight_loss", "fitness"], ["office_goers", "young_adults"]),
    ("GreenBowl Clean Kitchen", "meal_prep", "mid", "Plant-forward salad bowls, millet khichdi, and high-protein tiffins for busy professionals. Needs eco-friendly meal containers and reliable delivery.", ["wellness", "healthy_meals", "daily_meals"], ["office_goers", "urban_foodies"]),
    ("FitFuel Tiffins", "meal_prep", "budget", "Affordable high-protein meal boxes tailored for college athletes and gym-goers. Looking to join collective produce and packaging procurement.", ["fitness", "budget_dining", "healthy_meals"], ["college_students", "young_adults"]),

    # 2 physio clinics
    ("MoveWell Sports Physio", "physio_clinic", "mid", "Evidence-based sports physiotherapy and posture rehab clinic in Baner. Collaborates with personal trainers for injury prevention referrals.", ["rehab", "wellness", "fitness"], ["office_goers", "young_adults"]),
    ("Spandan Spine & Rehab Clinic", "physio_clinic", "mid", "Neighborhood physiotherapy and dry-needling clinic in Kothrud helping desk workers and runners recover mobility.", ["rehab", "stress_relief", "wellness"], ["pune_families", "office_goers"]),

    # 3 florists / event planners
    ("Petals & Posies Pune", "florist", "mid", "Artisanal floral studio crafting birthday bouquets, wedding garlands, and cafe table arrangements. Pairs naturally with custom cake bakeries.", ["celebrations", "gifting", "decor"], ["pune_families", "young_adults"]),
    ("Utsav Moments Event Planners", "event_planner", "premium", "Boutique celebration and corporate event agency in Baner organizing birthdays, baby showers, and brand pop-ups.", ["celebrations", "corporate_events", "community_events"], ["pune_families", "corporate_teams"]),
    ("Kothrud Bloom & Decor", "florist", "budget", "Fresh flower and balloon decor shop serving neighborhood birthdays and housewarmings. Open to cross-referrals with local bakeries.", ["celebrations", "decor", "gifting"], ["pune_families", "college_students"]),

    # 5 misc retail (3 of these + 1 bakery will have 0 edges for cold-start)
    ("Deccan Craft & Gift House", "retail", "mid", "Curated handmade gifts, scented candles, and greeting cards in Kothrud. Ideal partner for bakery gift hampers and festival bundles.", ["gifting", "celebrations", "local_shopping"], ["pune_families", "young_adults"]),
    ("Baner Organic Pantry", "retail", "premium", "Zero-waste organic grocery store stocking cold-pressed oils, millets, and artisanal honey.", ["wellness", "local_shopping", "healthy_snacks"], ["urban_foodies", "pune_families"]),
    ("Kothrud Stationery & Print", "retail", "budget", "Neighborhood print shop offering custom stickers, cake toppers, and menu cards for small businesses.", ["local_shopping", "branding", "packaging"], ["office_goers", "college_students"]),
    ("Vastra Handloom Boutique", "retail", "mid", "Independent ethnic wear and handloom studio seeking local lifestyle influencers and festival pop-up collaborations.", ["local_shopping", "gifting", "festive"], ["pune_families", "young_adults"]),
    ("Paws & Whiskers Pet Store", "retail", "mid", "Neighborhood pet nutrition and grooming boutique in Baner looking to build local community awareness.", ["local_shopping", "community_events", "wellness"], ["pune_families", "urban_foodies"]),
]

FREELANCER_SPECS = [
    ("Rohan Kulkarni Photography", "photographer", "mid", "Commercial food, product, and cafe lifestyle photographer based in Kothrud. Helps small bakeries and restaurants upgrade menu visuals.", ["branding", "visual_content", "celebrations"], ["young_adults", "urban_foodies"]),
    ("Meera Joshi Visuals", "photographer", "premium", "Editorial brand and event photographer covering Baner pop-ups, fitness transformations, and boutique product launches.", ["visual_content", "corporate_events", "branding"], ["urban_foodies", "corporate_teams"]),
    ("PixelCraft Studio by Aditya", "designer", "mid", "Freelance packaging and menu designer specializing in affordable D2C labels, QR flyers, and Instagram templates for Pune SMEs.", ["branding", "packaging", "visual_content"], ["office_goers", "young_adults"]),
    ("Neha Deshmukh Design", "designer", "budget", "Logo, sticker, and festive hamper packaging designer helping home-bakers and retail shops look shelf-ready.", ["packaging", "branding", "gifting"], ["pune_families", "college_students"]),
    ("ScaleLocal Growth by Kabir", "marketing_freelancer", "mid", "Performance marketing and Google Maps SEO specialist helping Pune clinics, gyms, and cafes boost local footfall.", ["local_marketing", "customer_acquisition", "branding"], ["office_goers", "corporate_teams"]),
    ("Tanvi Social & Content", "marketing_freelancer", "budget", "Short-form Reels strategist and WhatsApp community marketer for neighborhood food and retail brands.", ["local_marketing", "visual_content", "community_events"], ["young_adults", "college_students"]),
]

INFLUENCER_SPECS = [
    ("PuneFoodieDiaries (Sanya)", "influencer", "mid", "Hyperlocal Pune food and cafe explorer sharing honest bakery reviews, hidden gems, and weekend brunch reels.", 48000, "food_and_cafes", 84.0, ["food_discovery", "desserts", "coffee"], ["young_adults", "urban_foodies"]),
    ("FitWithAarav Pune", "influencer", "mid", "Pune-based fitness and clean-eating creator documenting gym routines, physio recovery, and local meal-prep reviews.", 32000, "fitness_and_wellness", 79.0, ["fitness", "healthy_meals", "wellness"], ["young_adults", "office_goers"]),
    ("KothrudLife & Local", "influencer", "budget", "Neighborhood lifestyle creator highlighting Kothrud boutiques, home bakers, and weekend community events.", 19500, "local_lifestyle", 91.0, ["local_shopping", "celebrations", "community_events"], ["pune_families", "college_students"]),
    ("BanerBuzz Creators", "influencer", "premium", "Curated Baner & Aundh lifestyle channel featuring boutique restaurants, florists, and luxury gifting hampers.", 65000, "lifestyle_and_gifting", 82.0, ["gifting", "fine_dining", "celebrations"], ["urban_foodies", "corporate_teams"]),
    ("StudentEats Pune", "influencer", "budget", "Budget food and hangout creator followed heavily by Pune university students looking for pocket-friendly cafes and tiffins.", 27000, "budget_food", 88.0, ["budget_dining", "tea_time", "snacks"], ["college_students", "young_adults"]),
]

SUPPLIER_SPECS = [
    ("Deccan Agro Flour Mills", "flour_supplier", "budget", "Wholesale supplier of baker's all-purpose flour, whole wheat, and specialty pastry flour with same-day Pune delivery.", ["flour", "raw_materials", "bulk_supply"], ["office_goers"], [("All-Purpose Flour", "kg", 1200.0, 200.0, 46.0), ("Whole Wheat Flour", "kg", 900.0, 150.0, 42.0)]),
    ("Sahyadri Grain & Milling Co.", "flour_supplier", "mid", "Quality-tested commercial baking flour and cake premixes supplying Kothrud and Baner bakeries.", ["flour", "raw_materials", "bakery_supply"], ["office_goers"], [("All-Purpose Flour", "kg", 850.0, 150.0, 47.0), ("Pastry Sugar", "kg", 500.0, 100.0, 52.0)]),
    ("Pune Millers Cooperative", "flour_supplier", "mid", "Cooperative grain distributor offering competitive slab pricing on baking flour for pooled small-business orders.", ["flour", "collective_procurement", "raw_materials"], ["office_goers"], [("All-Purpose Flour", "kg", 950.0, 150.0, 46.5), ("Millet Flour", "kg", 400.0, 80.0, 68.0)]),
    ("EcoPack Boxes & Containers", "packaging_supplier", "mid", "Supplier of food-grade kraft cake boxes, meal-prep containers, and custom-printed paper bags.", ["packaging", "eco_friendly", "bulk_supply"], ["office_goers"], [("Cake Boxes", "pcs", 2500.0, 400.0, 18.0), ("Meal Containers", "pcs", 4000.0, 500.0, 12.0)]),
    ("Krishna Fresh Dairy & Cream", "dairy_supplier", "mid", "Morning cold-chain supplier of whipping cream, unsalted butter, paneer, and fresh milk to Pune cafes and bakeries.", ["dairy", "raw_materials", "fresh_supply"], ["pune_families"], [("Unsalted Butter", "kg", 300.0, 50.0, 480.0), ("Fresh Cream", "litre", 450.0, 80.0, 210.0)]),
    ("Western Ghats Coffee & Produce", "coffee_supplier", "mid", "Direct-trade Chikmagalur coffee beans and farm-fresh hydroponic greens for Baner cafes and meal-prep kitchens.", ["coffee", "produce", "fresh_supply"], ["urban_foodies"], [("Arabica Coffee Beans", "kg", 250.0, 40.0, 680.0), ("Fresh Greens", "kg", 300.0, 50.0, 95.0)]),
]


def seed_database(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    random.seed(42)
    Faker.seed(42)
    fake = Faker("en_IN")

    db = SessionLocal()
    try:
        if db.query(Entity).count() > 0 and not reset:
            print("Database already seeded. Use --reset to drop and reseed.")
            return

        created_entities: list[Entity] = []

        # 1. 30 Businesses
        for name, cat, tier, desc, intents, tags in BUSINESS_SPECS:
            lat, lng = _jitter_coords()
            ent = Entity(
                name=name,
                type="business",
                category=cat,
                description=desc,
                lat=lat,
                lng=lng,
                price_tier=tier,
                monthly_spend=round(random.uniform(12000, 55000), 0),
                rating=round(random.uniform(4.0, 4.9), 1),
                owner_name=fake.name(),
                phone=fake.phone_number(),
            )
            db.add(ent)
            db.flush()
            for val in intents:
                db.add(Attribute(entity_id=ent.id, key="customer_intent", value=val, is_confirmed=True))
            for val in tags:
                db.add(Attribute(entity_id=ent.id, key="audience_tag", value=val, is_confirmed=True))
            created_entities.append(ent)

        # 2. 6 Freelancers
        for name, cat, tier, desc, intents, tags in FREELANCER_SPECS:
            lat, lng = _jitter_coords()
            ent = Entity(
                name=name,
                type="freelancer",
                category=cat,
                description=desc,
                lat=lat,
                lng=lng,
                price_tier=tier,
                monthly_spend=round(random.uniform(5000, 15000), 0),
                rating=round(random.uniform(4.2, 4.9), 1),
                owner_name=fake.name(),
                phone=fake.phone_number(),
            )
            db.add(ent)
            db.flush()
            for val in intents:
                db.add(Attribute(entity_id=ent.id, key="customer_intent", value=val, is_confirmed=True))
            for val in tags:
                db.add(Attribute(entity_id=ent.id, key="audience_tag", value=val, is_confirmed=True))
            created_entities.append(ent)

        # 3. 5 Influencers
        for name, cat, tier, desc, followers, niche, city_pct, intents, tags in INFLUENCER_SPECS:
            lat, lng = _jitter_coords()
            ent = Entity(
                name=name,
                type="influencer",
                category=cat,
                description=desc,
                lat=lat,
                lng=lng,
                price_tier=tier,
                monthly_spend=round(random.uniform(4000, 12000), 0),
                rating=round(random.uniform(4.3, 4.9), 1),
                owner_name=fake.name(),
                phone=fake.phone_number(),
                follower_count=followers,
                niche=niche,
                audience_city_pct=city_pct,
            )
            db.add(ent)
            db.flush()
            for val in intents:
                db.add(Attribute(entity_id=ent.id, key="customer_intent", value=val, is_confirmed=True))
            for val in tags:
                db.add(Attribute(entity_id=ent.id, key="audience_tag", value=val, is_confirmed=True))
            created_entities.append(ent)

        # 4. 6 Suppliers
        supplier_entities: list[Entity] = []
        for name, cat, tier, desc, intents, tags, inv_list in SUPPLIER_SPECS:
            lat, lng = _jitter_coords()
            ent = Entity(
                name=name,
                type="supplier",
                category=cat,
                description=desc,
                lat=lat,
                lng=lng,
                price_tier=tier,
                monthly_spend=round(random.uniform(20000, 80000), 0),
                rating=round(random.uniform(4.1, 4.8), 1),
                owner_name=fake.name(),
                phone=fake.phone_number(),
            )
            db.add(ent)
            db.flush()
            for val in intents:
                db.add(Attribute(entity_id=ent.id, key="customer_intent", value=val, is_confirmed=True))
            for val in tags:
                db.add(Attribute(entity_id=ent.id, key="audience_tag", value=val, is_confirmed=True))
            for item_name, unit, stock, reorder, price in inv_list:
                db.add(
                    InventoryItem(
                        entity_id=ent.id,
                        item_name=item_name,
                        unit=unit,
                        stock=stock,
                        reorder_level=reorder,
                        unit_price=price,
                    )
                )
            created_entities.append(ent)
            supplier_entities.append(ent)

        db.commit()

        # Helper lookup by name
        by_name = {e.name: e for e in created_entities}

        # 5. Inventory items for businesses (3-4 items per business)
        for ent in created_entities:
            if ent.type != "business":
                continue
            if ent.category == "bakery":
                items = [
                    ("All-Purpose Flour", "kg", 35.0, 25.0, 48.0),
                    ("Unsalted Butter", "kg", 14.0, 10.0, 490.0),
                    ("Cake Boxes", "pcs", 120.0, 60.0, 19.0),
                    ("Fresh Cream", "litre", 18.0, 12.0, 215.0),
                ]
            elif ent.category == "cafe":
                items = [
                    ("Arabica Coffee Beans", "kg", 18.0, 10.0, 690.0),
                    ("Fresh Cream", "litre", 25.0, 15.0, 210.0),
                    ("All-Purpose Flour", "kg", 22.0, 15.0, 49.0),
                ]
            elif ent.category == "restaurant":
                items = [
                    ("All-Purpose Flour", "kg", 45.0, 25.0, 48.0),
                    ("Fresh Greens", "kg", 28.0, 15.0, 98.0),
                    ("Meal Containers", "pcs", 220.0, 100.0, 13.0),
                ]
            elif ent.category == "meal_prep":
                items = [
                    ("Fresh Greens", "kg", 30.0, 18.0, 95.0),
                    ("Meal Containers", "pcs", 300.0, 150.0, 12.5),
                    ("Whole Wheat Flour", "kg", 40.0, 20.0, 44.0),
                ]
            else:
                items = [
                    ("Packaging Bags", "pcs", 150.0, 50.0, 15.0),
                    ("Promotional Flyers", "pcs", 200.0, 60.0, 6.0),
                    ("Gift Ribbons", "rolls", 25.0, 10.0, 45.0),
                ]
            for item_name, unit, stock, reorder, price in items:
                db.add(
                    InventoryItem(
                        entity_id=ent.id,
                        item_name=item_name,
                        unit=unit,
                        stock=stock,
                        reorder_level=reorder,
                        unit_price=price,
                    )
                )

        # 6. ~40 real edges. Deliberately leave 4 businesses with ZERO edges:
        #    - Aundh Sugar & Spice Bakes (bakery)
        #    - Baner Organic Pantry (retail)
        #    - Vastra Handloom Boutique (retail)
        #    - Paws & Whiskers Pet Store (retail)
        real_edges_spec = [
            ("Kothrud Crumb & Cake Studio", "Banyan Brew Coffee House", "DISTRIBUTES", 0.88),
            ("Kothrud Crumb & Cake Studio", "Sus Road Garden Cafe", "DISTRIBUTES", 0.82),
            ("Baner Butter & Whisk", "Baner Roast & Crumb", "DISTRIBUTES", 0.91),
            ("Baner Butter & Whisk", "Baner Bistro & Grill", "DISTRIBUTES", 0.85),
            ("Karve Nagar Bakehouse", "Paud Road Chai & Toast", "DISTRIBUTES", 0.84),
            ("Pashan Velvet Patisserie", "Bavdhan Book & Bean", "DISTRIBUTES", 0.80),
            ("Deccan Agro Flour Mills", "Kothrud Crumb & Cake Studio", "SUPPLIES", 0.92),
            ("Deccan Agro Flour Mills", "Karve Nagar Bakehouse", "SUPPLIES", 0.90),
            ("Sahyadri Grain & Milling Co.", "Baner Butter & Whisk", "SUPPLIES", 0.89),
            ("Pune Millers Cooperative", "Pashan Velvet Patisserie", "SUPPLIES", 0.86),
            ("EcoPack Boxes & Containers", "Kothrud Crumb & Cake Studio", "SUPPLIES", 0.87),
            ("EcoPack Boxes & Containers", "MacroBox Pune Meal Prep", "SUPPLIES", 0.91),
            ("EcoPack Boxes & Containers", "GreenBowl Clean Kitchen", "SUPPLIES", 0.89),
            ("EcoPack Boxes & Containers", "Deccan Tiffin & Thali", "SUPPLIES", 0.83),
            ("Krishna Fresh Dairy & Cream", "Baner Butter & Whisk", "SUPPLIES", 0.90),
            ("Krishna Fresh Dairy & Cream", "Banyan Brew Coffee House", "SUPPLIES", 0.86),
            ("Krishna Fresh Dairy & Cream", "Sahyadri Spice Kitchen", "SUPPLIES", 0.84),
            ("Western Ghats Coffee & Produce", "Baner Roast & Crumb", "SUPPLIES", 0.93),
            ("Western Ghats Coffee & Produce", "Banyan Brew Coffee House", "SUPPLIES", 0.88),
            ("Western Ghats Coffee & Produce", "MacroBox Pune Meal Prep", "SUPPLIES", 0.90),
            ("Western Ghats Coffee & Produce", "GreenBowl Clean Kitchen", "SUPPLIES", 0.87),
            ("PuneFoodieDiaries (Sanya)", "Kothrud Crumb & Cake Studio", "PROMOTES", 0.86),
            ("PuneFoodieDiaries (Sanya)", "Banyan Brew Coffee House", "PROMOTES", 0.85),
            ("PuneFoodieDiaries (Sanya)", "Wakad Courtyard Kitchen", "PROMOTES", 0.82),
            ("FitWithAarav Pune", "IronPulse Functional Studio", "PROMOTES", 0.88),
            ("FitWithAarav Pune", "MacroBox Pune Meal Prep", "PROMOTES", 0.87),
            ("KothrudLife & Local", "Petals & Posies Pune", "PROMOTES", 0.83),
            ("KothrudLife & Local", "Deccan Craft & Gift House", "PROMOTES", 0.80),
            ("BanerBuzz Creators", "Baner Bistro & Grill", "PROMOTES", 0.86),
            ("BanerBuzz Creators", "Utsav Moments Event Planners", "PROMOTES", 0.84),
            ("StudentEats Pune", "Paud Road Chai & Toast", "PROMOTES", 0.85),
            ("StudentEats Pune", "FitFuel Tiffins", "PROMOTES", 0.82),
            ("IronPulse Functional Studio", "MacroBox Pune Meal Prep", "REFERS", 0.93),
            ("IronPulse Functional Studio", "MoveWell Sports Physio", "REFERS", 0.90),
            ("Kothrud Core & Yoga Collective", "GreenBowl Clean Kitchen", "REFERS", 0.88),
            ("Kothrud Core & Yoga Collective", "Spandan Spine & Rehab Clinic", "REFERS", 0.89),
            ("Aarogya Transformation Lab", "MacroBox Pune Meal Prep", "REFERS", 0.91),
            ("Aarogya Transformation Lab", "MoveWell Sports Physio", "REFERS", 0.92),
            ("Utsav Moments Event Planners", "Petals & Posies Pune", "REFERS", 0.90),
            ("Utsav Moments Event Planners", "Baner Butter & Whisk", "REFERS", 0.87),
            ("Rohan Kulkarni Photography", "Kothrud Crumb & Cake Studio", "SERVES", 0.84),
            ("Meera Joshi Visuals", "Utsav Moments Event Planners", "SERVES", 0.88),
            ("PixelCraft Studio by Aditya", "MacroBox Pune Meal Prep", "SERVES", 0.82),
            ("Neha Deshmukh Design", "Kothrud Bloom & Decor", "SERVES", 0.79),
            ("ScaleLocal Growth by Kabir", "MoveWell Sports Physio", "SERVES", 0.85),
            ("Tanvi Social & Content", "Wakad Courtyard Kitchen", "SERVES", 0.81),
            ("Kothrud Stationery & Print", "Deccan Craft & Gift House", "SUPPLIES", 0.78),
        ]

        for src_name, tgt_name, rel, wt in real_edges_spec:
            s = by_name.get(src_name)
            t = by_name.get(tgt_name)
            if s and t:
                db.add(
                    Edge(
                        source_id=s.id,
                        target_id=t.id,
                        relation_type=rel,
                        weight=wt,
                        is_virtual=False,
                    )
                )

        # 7. 3 scripted DemandEvents (one guaranteed bakery flour shortage with 3+ close suppliers)
        bakery1 = by_name["Kothrud Crumb & Cake Studio"]
        cafe1 = by_name["Banyan Brew Coffee House"]
        meal1 = by_name["MacroBox Pune Meal Prep"]

        db.add_all(
            [
                DemandEvent(
                    entity_id=bakery1.id,
                    item_name="All-Purpose Flour",
                    demand_delta=65.0,
                    description="Ganesh Chaturthi & weekend wedding cake surge requiring 65kg extra flour",
                    status="pending",
                ),
                DemandEvent(
                    entity_id=cafe1.id,
                    item_name="Arabica Coffee Beans",
                    demand_delta=12.0,
                    description="College fest week espresso rush",
                    status="pending",
                ),
                DemandEvent(
                    entity_id=meal1.id,
                    item_name="Meal Containers",
                    demand_delta=180.0,
                    description="New corporate wellness tie-up increasing daily tiffin volume",
                    status="pending",
                ),
            ]
        )

        db.commit()

        # 8. Ground truth for 5 chosen businesses for /benchmark Precision@K
        gt_businesses = {
            bakery1.id: [
                by_name["Banyan Brew Coffee House"].id,
                by_name["Sus Road Garden Cafe"].id,
                by_name["Deccan Agro Flour Mills"].id,
                by_name["EcoPack Boxes & Containers"].id,
                by_name["PuneFoodieDiaries (Sanya)"].id,
                by_name["Rohan Kulkarni Photography"].id,
                by_name["Utsav Moments Event Planners"].id,
            ],
            by_name["IronPulse Functional Studio"].id: [
                by_name["MacroBox Pune Meal Prep"].id,
                by_name["MoveWell Sports Physio"].id,
                by_name["FitWithAarav Pune"].id,
                by_name["GreenBowl Clean Kitchen"].id,
                by_name["Spandan Spine & Rehab Clinic"].id,
            ],
            by_name["Banyan Brew Coffee House"].id: [
                by_name["Kothrud Crumb & Cake Studio"].id,
                by_name["Western Ghats Coffee & Produce"].id,
                by_name["Krishna Fresh Dairy & Cream"].id,
                by_name["PuneFoodieDiaries (Sanya)"].id,
                by_name["Rohan Kulkarni Photography"].id,
            ],
            by_name["MacroBox Pune Meal Prep"].id: [
                by_name["IronPulse Functional Studio"].id,
                by_name["Aarogya Transformation Lab"].id,
                by_name["EcoPack Boxes & Containers"].id,
                by_name["Western Ghats Coffee & Produce"].id,
                by_name["FitWithAarav Pune"].id,
            ],
            by_name["Utsav Moments Event Planners"].id: [
                by_name["Petals & Posies Pune"].id,
                by_name["Baner Butter & Whisk"].id,
                by_name["Meera Joshi Visuals"].id,
                by_name["BanerBuzz Creators"].id,
                by_name["Baner Bistro & Grill"].id,
            ],
        }
        GROUND_TRUTH_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(GROUND_TRUTH_PATH, "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in gt_businesses.items()}, f, indent=2)

        # 9. Add "New Store" entity (0 real edges) + 8 Demo Accounts (password: demo123)
        new_store = Entity(
            name="New Store",
            type="business",
            category="general",
            description="Brand-new independent store in Kothrud, Pune looking to build local partnerships and reach.",
            lat=18.5195,
            lng=73.8125,
            price_tier="mid",
            monthly_spend=15000.0,
            rating=4.5,
            owner_name="Aarav Mehta",
            phone="+91-9822001122",
        )
        db.add(new_store)
        db.flush()
        created_entities.append(new_store)
        by_name["New Store"] = new_store

        # AgentMandate for every entity
        for ent in created_entities:
            db.add(
                AgentMandate(
                    entity_id=ent.id,
                    enabled=True,
                    agent_status="Active",
                    max_spend_inr=25000.0 if ent.type == "business" else 40000.0,
                    min_margin_pct=15.0,
                    max_rounds=3,
                    auto_approve_threshold_inr=12000.0,
                )
            )

        demo_specs = [
            ("bakery@guildforge.in", "Sweet Crumbs Bakery", "business", "Kothrud Crumb & Cake Studio", False),
            ("cafe@guildforge.in", "Banyan Brew", "business", "Banyan Brew Coffee House", False),
            ("restaurant@guildforge.in", "Sahyadri Kitchen", "business", "Sahyadri Spice Kitchen", False),
            ("fitness@guildforge.in", "IronPulse Coach", "business", "IronPulse Functional Studio", False),
            ("photographer@guildforge.in", "Rohan Kulkarni", "freelancer", "Rohan Kulkarni Photography", False),
            ("influencer@guildforge.in", "Sanya (PuneFoodie)", "influencer", "PuneFoodieDiaries (Sanya)", False),
            ("supplier@guildforge.in", "Deccan Agro Mills", "supplier", "Deccan Agro Flour Mills", False),
            ("newstore@guildforge.in", "New Store Owner", "business", "New Store", True),
        ]

        pw_hash = hash_password("demo123")
        demo_entities: list[tuple[str, Entity, bool]] = []
        for email, disp, role, ent_name, is_new in demo_specs:
            ent = by_name[ent_name]
            db.add(
                UserAccount(
                    email=email,
                    password_hash=pw_hash,
                    role=role,
                    entity_id=ent.id,
                    display_name=disp,
                    is_new_user=is_new,
                )
            )
            demo_entities.append((role, ent, is_new))

        # 10. Seed 6 negotiations per non-new demo user in different states + notifications + marketing data
        neg_states = ["PROPOSED", "COUNTERED", "PENDING_APPROVAL", "CONFIRMED", "AGREED", "REJECTED"]
        partner_pool = [
            by_name["Banyan Brew Coffee House"],
            by_name["Deccan Agro Flour Mills"],
            by_name["PuneFoodieDiaries (Sanya)"],
            by_name["Rohan Kulkarni Photography"],
            by_name["EcoPack Boxes & Containers"],
            by_name["Utsav Moments Event Planners"],
            by_name["MacroBox Pune Meal Prep"],
            by_name["MoveWell Sports Physio"],
        ]

        for role, ent, is_new in demo_entities:
            if is_new:
                db.add(
                    Notification(
                        entity_id=ent.id,
                        title="Welcome to GuildForge!",
                        body="Complete your 4-step onboarding wizard to discover local Pune partners.",
                        kind="system",
                        link_tab="wizard",
                    )
                )
                continue

            partners = [p for p in partner_pool if p.id != ent.id][:6]
            for idx, partner in enumerate(partners):
                st = neg_states[idx % len(neg_states)]
                is_inbound = role == "supplier" or (idx % 2 == 1)
                init_id = partner.id if is_inbound else ent.id
                part_id = ent.id if is_inbound else partner.id
                price = round(9500 + idx * 2400, 0)
                msgs = [
                    {
                        "round": 1,
                        "actor": by_name[ent.name].name if not is_inbound else partner.name,
                        "action": "propose",
                        "price_inr": price + 1500,
                        "margin_pct": 18.0,
                        "delivery_days": 2,
                        "terms": f"Initial proposal for {partner.category.replace('_', ' ')} collaboration in Pune.",
                        "valid": True,
                        "timestamp": "2026-12-03T10:15:00Z",
                    }
                ]
                if st in ("COUNTERED", "PENDING_APPROVAL", "CONFIRMED", "AGREED"):
                    msgs.append(
                        {
                            "round": 2,
                            "actor": partner.name if not is_inbound else ent.name,
                            "action": "counter" if st == "COUNTERED" else "accept",
                            "price_inr": price,
                            "margin_pct": 17.5,
                            "delivery_days": 2,
                            "terms": "Countered with volume slab discount and Net-7 Pune delivery.",
                            "valid": True,
                            "timestamp": "2026-12-03T11:30:00Z",
                        }
                    )

                db.add(
                    Negotiation(
                        initiator_id=init_id,
                        partner_id=part_id,
                        item_or_service=f"{partner.category.replace('_', ' ').title()} Guild Package",
                        relation_type="SUPPLIES" if partner.type == "supplier" else ("PROMOTES" if partner.type == "influencer" else "COMPLEMENTS"),
                        goal="supply" if partner.type == "supplier" else "cross_promo",
                        quantity=40 + idx * 10,
                        max_spend_inr=25000.0,
                        min_margin_pct=15.0,
                        max_delivery_days=3,
                        proposed_price_inr=price,
                        final_price_inr=price if st == "CONFIRMED" else None,
                        margin_pct=17.5,
                        delivery_days=2,
                        state=st,
                        round_count=len(msgs),
                        messages_json=json.dumps(msgs),
                        constraint_violations=1 if st == "REJECTED" else 0,
                        est_savings_inr=round(price * 0.14, 0) if st in ("CONFIRMED", "PENDING_APPROVAL") else 0.0,
                        reach_gain=round(3.5 + idx * 1.1, 1),
                        unread_by_initiator=st in ("COUNTERED", "PENDING_APPROVAL"),
                        unread_by_partner=st == "PROPOSED",
                    )
                )

            db.add_all(
                [
                    Notification(
                        entity_id=ent.id,
                        title="Pending deal approval",
                        body=f"Your agent negotiated a 14% savings offer ready for your sign-off.",
                        kind="deal",
                        link_tab="inbox",
                    ),
                    Notification(
                        entity_id=ent.id,
                        title="New 2nd-degree opportunity unlocked",
                        body="A partner's recent collaboration opened 3 nearby Pune matches.",
                        kind="negotiation",
                        link_tab="network",
                    ),
                ]
            )

            # Seed Campaign, Posts, ReferralCode, ReachMetric trend
            camp = Campaign(
                entity_id=ent.id,
                partner_id=partners[0].id,
                goal="cross-promo",
                title=f"{ent.name} x {partners[0].name} Pune Weekend Collab",
                platform_content_json=json.dumps(
                    {
                        "instagram_caption": f"Pune's finest neighborhood collab! Visit {ent.name} & {partners[0].name} this weekend.",
                        "hashtags": ["#PuneFoodies", "#KothrudLocal", "#GuildForgeCollab"],
                        "reel_idea": "15s behind-the-scenes swap between both founders.",
                        "whatsapp_broadcast": f"Hi Pune! Show code GUILD15 at {ent.name} for 15% off.",
                        "google_business_post": f"Weekend Guild Special with {partners[0].name} — limited bundles available.",
                    }
                ),
                tokens_used=310,
                status="active",
                estimated_reach=14500,
            )
            db.add(camp)
            db.flush()

            db.add_all(
                [
                    Post(
                        campaign_id=camp.id,
                        entity_id=ent.id,
                        platform="Instagram",
                        content=f"Weekend Guild Reel with {partners[0].name}",
                        scheduled_day=4,
                        status="published",
                        impressions=4200,
                        clicks=310,
                    ),
                    Post(
                        campaign_id=camp.id,
                        entity_id=ent.id,
                        platform="WhatsApp",
                        content=f"Broadcast offer with code GUILD{ent.id}",
                        scheduled_day=8,
                        status="scheduled",
                        impressions=1800,
                        clicks=195,
                    ),
                ]
            )
            db.add(
                ReferralCode(
                    campaign_id=camp.id,
                    entity_id=ent.id,
                    partner_id=partners[0].id,
                    code=f"GUILD{ent.id}X",
                    offer_text="15% off cross-promo bundle",
                    redemptions=18 + ent.id,
                )
            )
            for day_i in range(1, 8):
                db.add(
                    ReachMetric(
                        entity_id=ent.id,
                        day_label=f"Day {day_i}",
                        reach_score=round(28.0 + day_i * 3.2, 1),
                        impressions=900 + day_i * 420,
                        clicks=65 + day_i * 28,
                        redemptions=4 + day_i * 2,
                        new_customers=3 + day_i,
                    )
                )

        db.commit()

        # Print row counts
        print("=== GuildForge Seed Complete ===")
        print(f"Entities:       {db.query(Entity).count()}")
        print(f"UserAccounts:   {db.query(UserAccount).count()}")
        print(f"AgentMandates:  {db.query(AgentMandate).count()}")
        print(f"Negotiations:   {db.query(Negotiation).count()}")
        print(f"Notifications:  {db.query(Notification).count()}")
        print(f"Campaigns:      {db.query(Campaign).count()}")
        print(f"Attributes:     {db.query(Attribute).count()}")
        print(f"Edges (real):   {db.query(Edge).count()}")
        print(f"InventoryItems: {db.query(InventoryItem).count()}")
        print(f"DemandEvents:   {db.query(DemandEvent).count()}")
        print(f"GroundTruth:    {len(gt_businesses)} businesses -> {GROUND_TRUTH_PATH}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed GuildForge database")
    parser.add_argument("--reset", action="store_true", help="Drop and reseed all tables")
    args = parser.parse_args()
    seed_database(reset=args.reset)
