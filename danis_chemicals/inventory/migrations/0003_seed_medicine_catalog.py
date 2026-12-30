from django.db import migrations


CATEGORIES = [
    ('Pain & Fever Relief', 'pain-fever-relief', 'bi-thermometer-half'),
    ('Cough, Cold & Allergy', 'cough-cold-allergy', 'bi-droplet'),
    ('Digestive Health', 'digestive-health', 'bi-heart-pulse'),
    ('Oral Rehydration & Child Health', 'oral-rehydration-child-health', 'bi-capsule'),
    ('Vitamins & Supplements', 'vitamins-supplements', 'bi-heart-pulse'),
    ('Skin Care', 'skin-care', 'bi-sparkles'),
    ('First Aid & Antiseptics', 'first-aid-antiseptics', 'bi-bandaid'),
]

MEDICINE_NAMES = [
    'Paracetamol',
    'Ibuprofen',
    'Aspirin',
    'Diclofenac Gel',
    'Cetirizine',
    'Loratadine',
    'Chlorpheniramine',
    'Dextromethorphan',
    'Guaifenesin',
    'Oral Rehydration Salts (ORS)',
    'Zinc Sulfate',
    'Loperamide',
    'Aluminium Hydroxide + Magnesium Hydroxide',
    'Omeprazole',
    'Ascorbic Acid (Vitamin C)',
    'Multivitamins',
    'Folic Acid',
    'Clotrimazole Cream',
    'Calamine Lotion',
    'Hydrocortisone 1% Cream',
    'Povidone-Iodine',
    'Chlorhexidine',
    'Saline Nasal Drops',
]


def seed_medicine_catalog(apps, schema_editor):
    Category = apps.get_model('inventory', 'Category')
    MedicineName = apps.get_model('inventory', 'MedicineName')

    for name, slug, icon_class in CATEGORIES:
        if not Category.objects.filter(name__iexact=name).exists() and not Category.objects.filter(slug=slug).exists():
            Category.objects.create(name=name, slug=slug, icon_class=icon_class)

    for name in MEDICINE_NAMES:
        if not MedicineName.objects.filter(name__iexact=name).exists():
            MedicineName.objects.create(name=name)


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0002_medicinename'),
    ]

    operations = [
        migrations.RunPython(seed_medicine_catalog, migrations.RunPython.noop),
    ]
