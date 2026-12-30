from datetime import timedelta

from django.db import migrations
from django.utils import timezone


CATEGORIES = [
    ('Antimalarials & Travel Health', 'antimalarials-travel-health', 'bi-sun'),
    ('Eye, Ear & Nasal Care', 'eye-ear-nasal-care', 'bi-droplet'),
    ('Women’s Health', 'womens-health', 'bi-heart'),
]

MEDICINES = [
    ('Pain & Fever Relief', 'Naproxen', '250 mg tablets', '18.00', 24),
    ('Pain & Fever Relief', 'Aspirin', '300 mg tablets', '8.50', 30),
    ('Pain & Fever Relief', 'Diclofenac Tablets', '50 mg tablets', '12.00', 24),
    ('Pain & Fever Relief', 'Mentholated Rub', '50 g jar', '16.00', 20),
    ('Cough, Cold & Allergy', 'Cough Suppressant Syrup', '100 ml bottle', '25.00', 20),
    ('Cough, Cold & Allergy', 'Expectorant Syrup', '100 ml bottle', '24.00', 20),
    ('Cough, Cold & Allergy', 'Phenylephrine Tablets', '10 mg tablets', '14.00', 24),
    ('Cough, Cold & Allergy', 'Acetylcysteine Sachets', '200 mg sachets', '32.00', 18),
    ('Cough, Cold & Allergy', 'Xylometazoline Nasal Spray', '0.1% nasal spray', '28.00', 18),
    ('Digestive Health', 'Antacid Tablets', 'Chewable tablets', '15.00', 30),
    ('Digestive Health', 'Simethicone Drops', '100 mg/ml drops', '22.00', 18),
    ('Digestive Health', 'Hyoscine Butylbromide', '10 mg tablets', '18.00', 20),
    ('Digestive Health', 'Bismuth Subsalicylate', '120 ml suspension', '30.00', 16),
    ('Digestive Health', 'Ranitidine', '150 mg tablets', '16.00', 20),
    ('Vitamins & Supplements', 'Vitamin B Complex', 'Tablets', '24.00', 30),
    ('Vitamins & Supplements', 'Vitamin D3', '1000 IU tablets', '35.00', 24),
    ('Vitamins & Supplements', 'Vitamin B12', '1000 mcg tablets', '38.00', 20),
    ('Vitamins & Supplements', 'Ferrous Sulfate', '200 mg tablets', '14.00', 30),
    ('Vitamins & Supplements', 'Zinc Tablets', '50 mg tablets', '20.00', 24),
    ('Vitamins & Supplements', 'Calcium with Vitamin D', 'Tablets', '42.00', 20),
    ('Oral Rehydration & Child Health', 'ORS Sachets', 'Electrolyte sachets', '6.00', 50),
    ('Oral Rehydration & Child Health', 'Zinc Dispersible Tablets', '20 mg tablets', '12.00', 40),
    ('Oral Rehydration & Child Health', 'Children’s Paracetamol Syrup', '120 mg/5 ml syrup', '28.00', 24),
    ('Skin Care', 'Antifungal Cream', '2% cream', '20.00', 20),
    ('Skin Care', 'Clotrimazole Cream', '1% cream', '18.00', 24),
    ('Skin Care', 'Petroleum Jelly', '50 g jar', '12.00', 30),
    ('Skin Care', 'Sunscreen Lotion', 'SPF 50 lotion', '55.00', 16),
    ('First Aid & Antiseptics', 'Alcohol Swabs', 'Pack of 100', '18.00', 30),
    ('First Aid & Antiseptics', 'Sterile Gauze Pads', 'Pack of 10', '20.00', 30),
    ('First Aid & Antiseptics', 'Elastic Bandage', 'Medium roll', '14.00', 24),
    ('First Aid & Antiseptics', 'Adhesive Plaster', 'Roll', '10.00', 30),
    ('Eye, Ear & Nasal Care', 'Artificial Tears', '10 ml eye drops', '38.00', 18),
    ('Eye, Ear & Nasal Care', 'Carbamide Peroxide Ear Drops', '10 ml drops', '32.00', 18),
    ('Eye, Ear & Nasal Care', 'Chloramphenicol Eye Drops', '0.5% eye drops', '30.00', 16),
    ('Women’s Health', 'Folic Acid', '5 mg tablets', '10.00', 30),
    ('Women’s Health', 'Iron and Folic Acid', 'Tablets', '18.00', 30),
    ('Women’s Health', 'Oral Contraceptive', '28-tablet pack', '35.00', 12),
]


def expand_catalog(apps, schema_editor):
    Category = apps.get_model('inventory', 'Category')
    MedicineName = apps.get_model('inventory', 'MedicineName')
    Product = apps.get_model('inventory', 'Product')

    for name, slug, icon_class in CATEGORIES:
        Category.objects.update_or_create(
            slug=slug,
            defaults={'name': name, 'icon_class': icon_class},
        )

    expiry_date = timezone.localdate() + timedelta(days=730)

    for category_name, medicine_name, dosage, price, stock in MEDICINES:
        category = Category.objects.filter(name=category_name).first()
        if category is None:
            continue

        MedicineName.objects.get_or_create(
            name=medicine_name,
            dosage_or_pack=dosage,
            defaults={'category': category},
        )

        Product.objects.get_or_create(
            name=medicine_name,
            dosage_or_pack=dosage,
            defaults={
                'category': category,
                'description': '',
                'unit_price': price,
                'stock_quantity': stock,
                'low_stock_threshold': 10,
                'expiry_date': expiry_date,
                'is_active': True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0004_medicine_category_and_dosage'),
    ]

    operations = [
        migrations.RunPython(expand_catalog, migrations.RunPython.noop),
    ]
