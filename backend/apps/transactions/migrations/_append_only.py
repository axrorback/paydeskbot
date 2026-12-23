from django.db import migrations

from apps.core.db import append_only


class Migration(migrations.Migration):
    dependencies = [("transactions", "")]

    operations = [append_only("transactions_transaction")]
