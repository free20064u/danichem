import django.db.models.deletion
from django.db import migrations, models


MEDICINE_DETAILS = {
    'paracetamol': ('pain-fever-relief', '500 mg tablets'),
    'ibuprofen': ('pain-fever-relief', '200 mg tablets'),
    'aspirin': ('pain-fever-relief', '300 mg tablets'),
    'diclofenac gel': ('pain-fever-relief', '1% topical gel'),
    'cetirizine': ('cough-cold-allergy', '10 mg tablets'),
    'loratadine': ('cough-cold-allergy', '10 mg tablets'),
    'chlorpheniramine': ('cough-cold-allergy', '4 mg tablets'),
    'dextromethorphan': ('cough-cold-allergy', '15 mg/5 ml syrup'),
    'guaifenesin': ('cough-cold-allergy', '100 mg/5 ml syrup'),
    'oral rehydration salts (ors)': ('oral-rehydration-child-health', 'ORS sachet'),
    'zinc sulfate': ('oral-rehydration-child-health', '20 mg dispersible tablets'),
    'loperamide': ('digestive-health', '2 mg capsules'),
    'aluminium hydroxide + magnesium hydroxide': ('digestive-health', 'Oral suspension'),
    'omeprazole': ('digestive-health', '20 mg capsules'),
    'ascorbic acid (vitamin c)': ('vitamins-supplements', '500 mg tablets'),
    'multivitamins': ('vitamins-supplements', 'Tablets'),
    'folic acid': ('vitamins-supplements', '5 mg tablets'),
    'clotrimazole cream': ('skin-care', '1% cream'),
    'calamine lotion': ('skin-care', 'Lotion'),
    'hydrocortisone 1% cream': ('skin-care', '1% cream'),
    'povidone-iodine': ('first-aid-antiseptics', '10% solution'),
    'chlorhexidine': ('first-aid-antiseptics', '0.05% solution'),
    'saline nasal drops': ('cough-cold-allergy', '0.9% nasal drops'),
}


def populate_medicine_details(apps, schema_editor):
    Category = apps.get_model('inventory', 'Category')
    MedicineName = apps.get_model('inventory', 'MedicineName')
    Product = apps.get_model('inventory', 'Product')

    def fallback_category():
        category = Category.objects.order_by('pk').first()
        if category is None:
            category = Category.objects.create(
                name='Other',
                slug='other',
                icon_class='bi-capsule',
            )
        return category

    for medicine in MedicineName.objects.order_by('pk'):
        product = Product.objects.filter(name__iexact=medicine.name).order_by('pk').first()
        if product:
            medicine.category_id = product.category_id
            medicine.dosage_or_pack = product.dosage_or_pack
        else:
            details = MEDICINE_DETAILS.get(medicine.name.lower())
            category = Category.objects.filter(slug=details[0]).first() if details else None
            medicine.category_id = (category or fallback_category()).pk
            medicine.dosage_or_pack = details[1] if details else 'Specify dosage/pack'
        medicine.save(update_fields=['category', 'dosage_or_pack'])

    for product in Product.objects.order_by('pk'):
        exists = MedicineName.objects.filter(
            name__iexact=product.name,
            dosage_or_pack__iexact=product.dosage_or_pack,
        ).exists()
        if not exists:
            MedicineName.objects.create(
                name=product.name,
                category_id=product.category_id,
                dosage_or_pack=product.dosage_or_pack,
            )


class Migration(migrations.Migration):

    dependencies = [
        ('inventory', '0003_seed_medicine_catalog'),
    ]

    operations = [
        migrations.AlterField(
            model_name='medicinename',
            name='name',
            field=models.CharField(max_length=180),
        ),
        migrations.AddField(
            model_name='medicinename',
            name='category',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='medicines',
                to='inventory.category',
            ),
        ),
        migrations.AddField(
            model_name='medicinename',
            name='dosage_or_pack',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.RunPython(populate_medicine_details, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='medicinename',
            name='category',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='medicines',
                to='inventory.category',
            ),
        ),
        migrations.AlterField(
            model_name='medicinename',
            name='dosage_or_pack',
            field=models.CharField(help_text='e.g., 500mg tablets or 120ml bottle', max_length=100),
        ),
        migrations.AddConstraint(
            model_name='medicinename',
            constraint=models.UniqueConstraint(
                fields=('name', 'dosage_or_pack'),
                name='unique_medicine_name_dosage',
            ),
        ),
    ]
