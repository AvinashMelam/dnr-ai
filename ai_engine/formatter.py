import json
from decimal import Decimal


def format_answer(records):

    if not records:
        return "No records found."

    # Convert Decimal values to float
    cleaned_records = []

    for row in records:

        cleaned = {}

        for key, value in row.items():

            if isinstance(value, Decimal):
                cleaned[key] = float(value)
            else:
                cleaned[key] = value

        cleaned_records.append(cleaned)

    # One record
    if len(cleaned_records) == 1:

        answer = ""

        for key, value in cleaned_records[0].items():
            answer += f"{key}: {value}\n"

        return answer

    # Multiple records
    return json.dumps(cleaned_records, indent=4)