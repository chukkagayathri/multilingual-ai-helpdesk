"""Create review_sheet.xlsx: 20 reply drafts and the training sentences for a Hindi or Bangla speaker to check."""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from drafts import template_reply
from generate_data import ISSUES

NAMES = {"hi": "Hindi (Devanagari)", "bn": "Bangla (Bengali script)",
         "hinglish": "Hinglish (Hindi in English letters)", "banglish": "Banglish (Bangla in English letters)"}
CATEGORIES = ("billing", "technical", "security", "account", "other")


def build(path="review_sheet.xlsx"):
    book = Workbook()
    sheet = book.active
    sheet.title = "Review"
    sheet["A1"], sheet["A2"] = "Reviewer name:", "Date:"
    sheet["A1"].font = sheet["A2"].font = Font(bold=True)
    sheet["A3"] = ("Please read each reply as a customer would. Mark Correct = Yes only if the grammar, wording and "
                   "tone are natural. Otherwise write your better version in the last column.")
    sheet.merge_cells("A3:G3")
    sheet["A3"].alignment = Alignment(wrap_text=True)
    sheet.row_dimensions[3].height = 36
    headers = ["No.", "Language", "Problem type", "Reply to check", "Correct? (Yes/No)", "Tone OK? (Yes/No)", "Your better wording / notes"]
    sheet.append([])
    sheet.append(headers)
    for cell in sheet[5]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B7A53")
    number = 0
    for language, label in NAMES.items():
        for category in CATEGORIES:
            number += 1
            text = template_reply({"language": language, "category": category, "customer_name": "Asha"}, "HD-00001")
            sheet.append([number, label, category, text, "", "", ""])
    for width, column in zip((6, 26, 14, 70, 16, 16, 55), "ABCDEFG"):
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=6, max_row=25):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    check = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    sheet.add_data_validation(check)
    check.add("E6:F25")
    sheet.freeze_panes = "A6"
    add_sentence_sheet(book)
    book.save(path)
    return number


def add_sentence_sheet(book):
    """Second sheet: the training sentences written in Hindi, Bangla and their romanised forms."""
    sheet = book.create_sheet("Training sentences")
    sheet.append(["No.", "Language", "Problem type", "Sentence to check", "Natural? (Yes/No)", "Your better wording / notes"])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B7A53")
    number = 0
    for language, label in NAMES.items():
        for category in CATEGORIES:
            for text in ISSUES[language][category]:
                number += 1
                sheet.append([number, label, category, text, "", ""])
    for width, column in zip((6, 26, 14, 80, 16, 55), "ABCDEF"):
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    check = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    sheet.add_data_validation(check)
    check.add(f"E2:E{number + 1}")
    sheet.freeze_panes = "A2"


if __name__ == "__main__":
    print(f"Wrote review_sheet.xlsx with {build()} replies")
