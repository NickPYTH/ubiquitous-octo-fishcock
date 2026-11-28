from django.contrib.postgres.search import SearchVectorField
from django.db import migrations, models
import django.contrib.postgres.indexes


class Migration(migrations.Migration):
    dependencies = [
        ("rag", "0003_embedding_dim_1024"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="structure",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="chunk",
            name="search_vector",
            field=SearchVectorField(null=True),
        ),
        migrations.AddIndex(
            model_name="chunk",
            index=django.contrib.postgres.indexes.GinIndex(
                fields=["search_vector"],
                name="rag_chunk_search_vector_gin",
            ),
        ),
    ]
