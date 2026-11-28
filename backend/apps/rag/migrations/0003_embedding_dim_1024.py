from django.db import migrations
import pgvector.django


def clear_chunks(apps, schema_editor):
    Chunk = apps.get_model("rag", "Chunk")
    Chunk.objects.all().delete()
    Document = apps.get_model("rag", "Document")
    Document.objects.all().update(chunk_count=0, status="pending")


class Migration(migrations.Migration):
    dependencies = [
        ("rag", "0002_document_progress_hash"),
    ]

    operations = [
        migrations.RunPython(clear_chunks, migrations.RunPython.noop),
        migrations.RemoveIndex(
            model_name="chunk",
            name="rag_chunk_embedding_hnsw",
        ),
        migrations.AlterField(
            model_name="chunk",
            name="embedding",
            field=pgvector.django.VectorField(dimensions=384),
        ),
        migrations.AddIndex(
            model_name="chunk",
            index=pgvector.django.HnswIndex(
                ef_construction=64,
                fields=["embedding"],
                m=16,
                name="rag_chunk_embedding_hnsw",
                opclasses=["vector_cosine_ops"],
            ),
        ),
    ]
