from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('myapp', '0010_alter_hotarticle_options_hotarticle_is_pinned'),
    ]

    operations = [
        migrations.CreateModel(
            name='TrendAnalysis',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('generated_at', models.DateTimeField(db_index=True, verbose_name='生成时间')),
                ('payload', models.JSONField(default=dict, verbose_name='分析快照')),
            ],
            options={
                'ordering': ['-generated_at'],
                'verbose_name': 'AI 分析快照',
                'verbose_name_plural': 'AI 分析快照',
            },
        ),
    ]
