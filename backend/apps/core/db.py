"""Faqat qo'shish mumkin bo'lgan (append-only) jadvallar uchun PostgreSQL triggeri."""

from django.db import migrations

_FUNCTION = """
CREATE OR REPLACE FUNCTION paydesk_forbid_change() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION '% jadvali faqat qo''shish uchun: % taqiqlangan', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'restrict_violation';
END;
$$ LANGUAGE plpgsql;
"""


def append_only(table: str) -> migrations.RunSQL:
    return migrations.RunSQL(
        sql=f"""{_FUNCTION}
CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON {table}
FOR EACH ROW EXECUTE FUNCTION paydesk_forbid_change();""",
        reverse_sql=f"DROP TRIGGER IF EXISTS {table}_append_only ON {table};",
    )
