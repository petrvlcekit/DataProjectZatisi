from dataclasses import dataclass


@dataclass(frozen=True)
class FileSchema:
    file_type: str
    source_system: str
    required_columns: frozenset[str]
    optional_columns: frozenset[str] = frozenset()
    description: str = ""


KNOWN_SCHEMAS = [
    FileSchema(
        file_type="apetee_reservations_v1",
        source_system="apetee",
        required_columns=frozenset({
            "Restaurant", "Date", "Time", "Guests", "Status", "Table", "Segment", "ID",
        }),
        description="Reservation export with separate Date and Time columns.",
    ),
    FileSchema(
        file_type="apetee_reservations_v2",
        source_system="apetee",
        required_columns=frozenset({
            "Datum", "Osoby", "Stoly", "Status", "Klub", "Restaurace", "ID_customer",
        }),
        description="Reservation export with Czech column names and restaurant column.",
    ),
    FileSchema(
        file_type="apetee_reservations_v3",
        source_system="apetee",
        required_columns=frozenset({
            "Datum a čas", "Osoby", "Stoly", "Stav", "Klub", "ID_customer",
        }),
        description="Reservation export with combined datetime and club column.",
    ),
    FileSchema(
        file_type="apetee_reservations_v4",
        source_system="apetee",
        required_columns=frozenset({"Datum a čas", "Osoby", "ID"}),
        optional_columns=frozenset({"Stoly", "Stav", "Klub", "Restaurace"}),
        description="Minimal reservation export with ID column.",
    ),
    FileSchema(
        file_type="apetee_reservations_v5",
        source_system="apetee",
        required_columns=frozenset({"Datum a čas", "Osoby", "ID klíč", "Jazyk"}),
        description="Minimal reservation export with ID key and language.",
    ),
    FileSchema(
        file_type="pos_orders_v1",
        source_system="pos",
        required_columns=frozenset({
            "CustomerKey", "City", "RecordNumber", "SourceKey", "RecipeDescription",
            "Date", "PriceCategoryKey", "Name", "AmountWithVAT", "DinnerLunchKey",
            "Language", "NumberOfCovers", "ID_customer",
        }),
        description="POS order export with SourceKey and Name segment column.",
    ),
    FileSchema(
        file_type="pos_orders_v2",
        source_system="pos",
        required_columns=frozenset({
            "CustomerKey", "City", "RecordNumber", "CenterKey", "RecipeDescription",
            "Date", "PriceCategoryKey", "Segment", "AmountWithVAT", "DinnerLunchKey",
            "Language", "NumberOfCovers", "ID_customer",
        }),
        description="POS order export with CenterKey and Segment column.",
    ),
    FileSchema(
        file_type="mailkit_sends",
        source_system="mailkit",
        required_columns=frozenset({
            "message_date", "date_sent", "ID_message", "ID_email", "ID_send",
            "ID_send_message", "campaign_name", "subject",
        }),
        optional_columns=frozenset({
            "id_customer", "ID_customer", "email_date", "message_status",
            "s_country", "s_city", "country", "city",
        }),
        description="Mailkit send export.",
    ),
    FileSchema(
        file_type="mailkit_responses",
        source_system="mailkit",
        required_columns=frozenset({
            "type", "link_type", "ID_user_list", "ID_send", "ID_message",
            "ID_url", "ID_send_message", "ID_log", "date", "ID_email",
        }),
        optional_columns=frozenset({
            "id_customer", "ID_customer", "campaign_name", "subject",
            "link_text", "link_url", "country", "city",
        }),
        description="Mailkit response event export.",
    ),
    FileSchema(
        file_type="mailkit_bounces",
        source_system="mailkit",
        required_columns=frozenset({
            "ID_SEND_MESSGE", "ID_UNDELIVERED_LOG", "RECIPIENT_STATUS",
            "CAMPAIGN_NAME", "BOUNCE_CAT", "ID_SEND", "STATUS", "SUBJECT",
            "TEXT_STATUS", "ID_EMAIL", "ID_USER_LIST", "ID_MESSAGE",
        }),
        optional_columns=frozenset({"id_customer", "ID_customer", "REMOTE_MTA"}),
        description="Mailkit bounce export.",
    ),
    FileSchema(
        file_type="mailkit_campaign_details",
        source_system="mailkit",
        required_columns=frozenset({
            "DELIVERED_COUNT", "CLICK_RATE", "FROM", "CLICK_RATE2", "DATE2",
            "SUBJECT", "UNSUBSCRIBE", "READ_COUNT", "CLICK_COUNT_U",
            "SEND_COUNT", "SPAM_REPORT", "DATE", "CLICK_COUNT", "ID_SEND",
            "READ_COUNT_U",
        }),
        description="Mailkit campaign details export.",
    ),
]


def normalize_columns(columns: list[str]) -> set[str]:
    return {str(column).strip() for column in columns}


def detect_file_schema(columns: list[str]) -> FileSchema | None:
    column_set = normalize_columns(columns)

    candidates: list[tuple[int, FileSchema]] = []

    for schema in KNOWN_SCHEMAS:
        if schema.required_columns.issubset(column_set):
            candidates.append((len(schema.required_columns), schema))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]
