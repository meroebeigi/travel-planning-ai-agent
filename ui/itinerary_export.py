"""Export generated itineraries to PDF and DOCX."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from docx import Document
from docx.shared import Inches, Pt

from xml.sax.saxutils import escape

from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)

from modules.activities.schemas import (
    Itinerary,
    ItineraryItemType,
    Activity,
    Preference,
)


def _format_date(value) -> str:
    return value.strftime("%A, %d %B %Y")


def _format_time(value) -> str:
    return value.strftime("%H:%M")


def _format_price(value: float | None) -> str:
    if value is None:
        return "Unknown"

    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _get_cost_text(item) -> str:
    """Format an item's estimated cost."""

    currency = item.currency or ""

    minimum = item.estimated_cost_per_person_minimum
    maximum = item.estimated_cost_per_person_maximum

    if minimum is None and maximum is None:
        if item.estimated_cost_per_person is None:
            return ""

        return (
            f"Estimated per person: {currency} "
            f"{_format_price(item.estimated_cost_per_person)}"
        )

    if minimum is not None and maximum is not None:
        if minimum == maximum:
            amount = _format_price(minimum)
        else:
            amount = (
                f"{_format_price(minimum)}–"
                f"{_format_price(maximum)}"
            )

    elif minimum is not None:
        amount = f"From {_format_price(minimum)}"

    else:
        amount = f"Up to {_format_price(maximum)}"

    return f"Estimated per person: {currency} {amount}"



def export_itinerary_docx(
    itinerary: Itinerary,
    unscheduled_activities: dict[Preference, list[Activity]] | None = None,
) -> str:
    """Create a styled DOCX file for the generated itinerary."""

    document = Document()

    # --------------------------------------------------
    # Page setup
    # --------------------------------------------------

    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    # --------------------------------------------------
    # Theme
    # --------------------------------------------------

    NAVY = "17324D"
    TEAL = "0D9488"
    GREY = "64748B"
    LIGHT_GREY = "F1F5F9"
    WHITE = "FFFFFF"

    styles = document.styles

    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(9)
    normal.font.color.rgb = RGBColor.from_string(NAVY)
    normal.paragraph_format.space_after = Pt(5)

    for style_name, size, color in [
        ("Heading 1", 19, NAVY),
        ("Heading 2", 12, TEAL),
        ("Heading 3", 10, NAVY),
    ]:
        style = styles[style_name]
        style.font.name = "Aptos Display"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(10)
        style.paragraph_format.space_after = Pt(5)

    # --------------------------------------------------
    # Helpers
    # --------------------------------------------------

    def shade_cell(cell, fill):
        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), fill)
        cell._tc.get_or_add_tcPr().append(shading)

    def set_cell_margins(cell, top=100, start=140, bottom=100, end=140):
        tc = cell._tc
        tc_pr = tc.get_or_add_tcPr()

        margins = OxmlElement("w:tcMar")

        for margin, value in [
            ("top", top),
            ("start", start),
            ("bottom", bottom),
            ("end", end),
        ]:
            node = OxmlElement(f"w:{margin}")
            node.set(qn("w:w"), str(value))
            node.set(qn("w:type"), "dxa")
            margins.append(node)

        tc_pr.append(margins)

    def add_text(paragraph, text, bold=False, color=None, size=None):
        run = paragraph.add_run(str(text))
        run.bold = bold

        if color:
            run.font.color.rgb = RGBColor.from_string(color)

        if size:
            run.font.size = Pt(size)

        return run

    def add_labeled_paragraph(label, value):
        if value is None or value == "":
            return

        paragraph = document.add_paragraph()
        add_text(paragraph, f"{label}: ", bold=True, color=GREY)
        add_text(paragraph, value)

    def add_url_paragraph(label, url):
        if not url:
            return

        paragraph = document.add_paragraph()
        add_text(paragraph, f"{label}: ", bold=True, color=GREY)
        add_text(paragraph, url, color=TEAL)

    def add_item_card(item):
        table = document.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

        cell = table.cell(0, 0)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        shade_cell(cell, LIGHT_GREY)
        set_cell_margins(cell)

        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.space_after = Pt(4)

        start = _format_time(item.start_time)
        end = _format_time(item.end_time)

        add_text(
            paragraph,
            f"{start}–{end}  ",
            bold=True,
            color=TEAL,
            size=10,
        )

        add_text(
            paragraph,
            item.title,
            bold=True,
            color=NAVY,
            size=11,
        )

        item_type = getattr(item.item_type, "value", item.item_type)
        type_paragraph = cell.add_paragraph()
        add_text(
            type_paragraph,
            str(item_type).replace("_", " ").title(),
            bold=True,
            color=GREY,
            size=8,
        )

        if item.description:
            cell.add_paragraph(item.description)

        if item.location:
            add_labeled_paragraph_in_cell(
                cell, "Location", item.location
            )

        if item.transport_mode:
            add_labeled_paragraph_in_cell(
                cell, "Transport", item.transport_mode
            )

        if item.transport_from or item.transport_to:
            route = (
                f"{item.transport_from or 'Unknown'} → "
                f"{item.transport_to or 'Unknown'}"
            )
            add_labeled_paragraph_in_cell(cell, "Route", route)

        if item.duration_minutes:
            add_labeled_paragraph_in_cell(
                cell, "Duration", f"{item.duration_minutes} minutes"
            )

        if item.highlights:
            add_labeled_paragraph_in_cell(
                cell, "Highlights", " • ".join(item.highlights)
            )

        if item.meal_details and item.meal_details.restaurant:
            restaurant = item.meal_details.restaurant
            add_labeled_paragraph_in_cell(
                cell, "Restaurant", restaurant.name
            )

            if restaurant.address:
                add_labeled_paragraph_in_cell(
                    cell, "Address", restaurant.address
                )

            if restaurant.cuisine:
                add_labeled_paragraph_in_cell(
                    cell, "Cuisine", restaurant.cuisine
                )

            if restaurant.source_url:
                add_labeled_paragraph_in_cell(
                    cell, "Restaurant link", restaurant.source_url
                )

        cost_text = _get_cost_text(item)
        if cost_text:
            add_labeled_paragraph_in_cell(
                cell, "Estimated cost", cost_text
            )

        if item.notes:
            add_labeled_paragraph_in_cell(
                cell, "Notes", " • ".join(item.notes)
                if isinstance(item.notes, list)
                else item.notes,
            )

        add_url_paragraph_in_cell(cell, "Official source", item.source_url)
        add_url_paragraph_in_cell(cell, "Booking", item.booking_url)

        document.add_paragraph().paragraph_format.space_after = Pt(2)

    def add_labeled_paragraph_in_cell(cell, label, value):
        if not value:
            return

        paragraph = cell.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(2)
        add_text(paragraph, f"{label}: ", bold=True, color=GREY)
        add_text(paragraph, value)

    def add_url_paragraph_in_cell(cell, label, url):
        if not url:
            return

        paragraph = cell.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(2)
        add_text(paragraph, f"{label}: ", bold=True, color=GREY)
        add_text(paragraph, url, color=TEAL)

    # --------------------------------------------------
    # Header
    # --------------------------------------------------

    eyebrow = document.add_paragraph()
    add_text(
        eyebrow,
        "YOUR PERSONAL TRAVEL PLAN",
        bold=True,
        color=TEAL,
        size=9,
    )

    title = document.add_heading(itinerary.destination, level=0)
    title.paragraph_format.space_after = Pt(4)

    dates = document.add_paragraph(
        f"{_format_date(itinerary.start_date)} – "
        f"{_format_date(itinerary.end_date)}"
    )
    dates.paragraph_format.space_after = Pt(3)

    timezone = document.add_paragraph()
    add_text(timezone, f"Timezone: {itinerary.timezone}", color=GREY, size=8)

    minimum = itinerary.estimated_cost_total_minimum
    maximum = itinerary.estimated_cost_total_maximum

    if minimum is not None or maximum is not None:
        if minimum is not None and maximum is not None:
            cost = (
                _format_price(minimum)
                if minimum == maximum or minimum > maximum
                else f"{_format_price(minimum)}–{_format_price(maximum)}"
            )
        elif minimum is not None:
            cost = f"From {_format_price(minimum)}"
        else:
            cost = f"Up to {_format_price(maximum)}"

        cost_paragraph = document.add_paragraph()
        add_text(
            cost_paragraph,
            f"Estimated activities cost: {itinerary.currency or ''} {cost}",
            bold=True,
            color=TEAL,
            size=11,
        )

        if itinerary.activity_costs_incomplete:
            note = document.add_paragraph(
                "Some activity prices are still unknown."
            )
            for run in note.runs:
                run.italic = True
                run.font.color.rgb = RGBColor.from_string(GREY)
                run.font.size = Pt(8)

    # --------------------------------------------------
    # Daily itinerary
    # --------------------------------------------------

    for day_number, day in enumerate(itinerary.days, start=1):
        document.add_heading(
            f"DAY {day_number}  |  {_format_date(day.date)}",
            level=1,
        )

        if day.summary:
            summary = document.add_paragraph(day.summary)
            for run in summary.runs:
                run.italic = True
                run.font.color.rgb = RGBColor.from_string(GREY)

        for item in day.items:
            add_item_card(item)

    # --------------------------------------------------
    # Unscheduled activities
    # --------------------------------------------------

    priority_order = [
        Preference.ABSOLUTELY,
        Preference.SOUNDS_GOOD,
        Preference.MAYBE,
    ]

    if unscheduled_activities and any(unscheduled_activities.values()):
        document.add_heading(
            "Selected Activities Not Scheduled",
            level=1,
        )

        document.add_paragraph(
            "These activities were selected by you but could not "
            "be included in the generated itinerary."
        )

        for preference in priority_order:
            activities = unscheduled_activities.get(preference, [])

            if not activities:
                continue

            document.add_heading(preference.value, level=2)

            for activity in activities:
                document.add_heading(activity.name, level=3)

                if activity.category:
                    add_labeled_paragraph(
                        "Category", activity.category
                    )

                if activity.description:
                    document.add_paragraph(activity.description)

                if activity.location:
                    add_labeled_paragraph(
                        "Location", activity.location
                    )

                add_url_paragraph(
                    "Source", activity.source_url
                )

    # --------------------------------------------------
    # Planning notes
    # --------------------------------------------------

    if itinerary.warnings:
        document.add_heading("Planning Notes", level=1)

        for warning in itinerary.warnings:
            document.add_paragraph(
                warning,
                style="List Bullet",
            )

    # --------------------------------------------------
    # Save
    # --------------------------------------------------

    with NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        output_path = tmp.name

    document.save(output_path)

    return output_path



def export_itinerary_pdf(
    itinerary: Itinerary,
    unscheduled_activities: dict[Preference, list[Activity]] | None = None,
) -> str:
    """Create a styled PDF file for the generated itinerary."""

    with NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        output_path = tmp.name

    NAVY = colors.HexColor("#17324D")
    TEAL = colors.HexColor("#0D9488")
    GREY = colors.HexColor("#64748B")
    LIGHT_GREY = colors.HexColor("#F1F5F9")
    WHITE = colors.white

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="TravelTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=27,
        leading=32,
        textColor=NAVY,
        alignment=TA_LEFT,
        spaceBefore=5,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="Eyebrow",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=TEAL,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="Subtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=15,
        textColor=GREY,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name="DayTitleCustom",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=NAVY,
        spaceBefore=15,
        spaceAfter=8,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="DaySummaryCustom",
        parent=styles["Normal"],
        fontSize=9,
        leading=14,
        textColor=GREY,
        spaceAfter=10,
    ))

    styles.add(ParagraphStyle(
        name="ItemTitleCustom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=NAVY,
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="ItemTypeCustom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=10,
        textColor=TEAL,
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="ItemBodyCustom",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=13,
        textColor=NAVY,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name="SmallGrey",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
        textColor=GREY,
        spaceAfter=3,
    ))

    styles.add(ParagraphStyle(
        name="CostCustom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=12,
        textColor=TEAL,
        spaceBefore=5,
        spaceAfter=3,
    ))

    styles.add(ParagraphStyle(
        name="SectionTitleCustom",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=NAVY,
        spaceBefore=18,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="SubsectionTitleCustom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=TEAL,
        spaceBefore=10,
        spaceAfter=5,
    ))

    document = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title=f"Travel Itinerary - {itinerary.destination}",
        author="Personalized Travel Planner",
    )

    story = []

    def safe(value):
        return escape(str(value)) if value is not None else ""

    def paragraph(text, style="ItemBodyCustom"):
        if text is not None and text != "":
            story.append(Paragraph(safe(text), styles[style]))

    def labeled(label, value):
        if value is not None and value != "":
            paragraph(
                f"<b>{safe(label)}:</b> {safe(value)}",
                "ItemBodyCustom",
            )

    def add_link(label, url):
        if not url:
            return

        from urllib.parse import urlparse

        parsed = urlparse(str(url))
        if parsed.scheme not in {"http", "https"}:
            return

        safe_url = safe(url)
        story.append(Paragraph(
            f'<b>{safe(label)}:</b> '
            f'<link href="{safe_url}" color="#0D9488">'
            f'{safe_url}</link>',
            styles["SmallGrey"],
        ))

    def add_item_card(item):
        content = []

        start = _format_time(item.start_time)
        end = _format_time(item.end_time)

        content.append(Paragraph(
            f'<font color="#0D9488"><b>{safe(start)}–{safe(end)}</b></font>'
            f'  <b>{safe(item.title)}</b>',
            styles["ItemTitleCustom"],
        ))

        item_type = getattr(item.item_type, "value", item.item_type)
        content.append(Paragraph(
            safe(str(item_type).replace("_", " ").title()),
            styles["ItemTypeCustom"],
        ))

        if item.description:
            content.append(Paragraph(
                safe(item.description),
                styles["ItemBodyCustom"],
            ))

        if item.location:
            content.append(Paragraph(
                f"<b>Location:</b> {safe(item.location)}",
                styles["SmallGrey"],
            ))

        if item.transport_mode:
            content.append(Paragraph(
                f"<b>Transport:</b> {safe(item.transport_mode)}",
                styles["SmallGrey"],
            ))

        if item.transport_from or item.transport_to:
            route = (
                f"{item.transport_from or 'Unknown'} → "
                f"{item.transport_to or 'Unknown'}"
            )
            content.append(Paragraph(
                f"<b>Route:</b> {safe(route)}",
                styles["SmallGrey"],
            ))

        if item.duration_minutes:
            content.append(Paragraph(
                f"<b>Duration:</b> {item.duration_minutes} minutes",
                styles["SmallGrey"],
            ))

        if item.highlights:
            content.append(Paragraph(
                f"<b>Highlights:</b> {safe(' • '.join(item.highlights))}",
                styles["ItemBodyCustom"],
            ))

        if item.meal_details and item.meal_details.restaurant:
            restaurant = item.meal_details.restaurant

            content.append(Paragraph(
                f"<b>Restaurant:</b> {safe(restaurant.name)}",
                styles["ItemBodyCustom"],
            ))

            if restaurant.address:
                content.append(Paragraph(
                    f"<b>Address:</b> {safe(restaurant.address)}",
                    styles["SmallGrey"],
                ))

            if restaurant.cuisine:
                content.append(Paragraph(
                    f"<b>Cuisine:</b> {safe(restaurant.cuisine)}",
                    styles["SmallGrey"],
                ))

            if restaurant.source_url:
                from urllib.parse import urlparse

                parsed = urlparse(str(restaurant.source_url))
                if parsed.scheme in {"http", "https"}:
                    url = safe(restaurant.source_url)
                    content.append(Paragraph(
                        f'<link href="{url}" color="#0D9488">'
                        'Restaurant link ↗</link>',
                        styles["SmallGrey"],
                    ))

        cost_text = _get_cost_text(item)
        if cost_text:
            content.append(Paragraph(
                safe(cost_text),
                styles["CostCustom"],
            ))

        if item.notes:
            notes = (
                " • ".join(item.notes)
                if isinstance(item.notes, list)
                else item.notes
            )
            content.append(Paragraph(
                f"<b>Notes:</b> {safe(notes)}",
                styles["SmallGrey"],
            ))

        for label, url in [
            ("Official source", item.source_url),
            ("Booking", item.booking_url),
        ]:
            if url:
                from urllib.parse import urlparse

                parsed = urlparse(str(url))
                if parsed.scheme in {"http", "https"}:
                    safe_url = safe(url)
                    content.append(Paragraph(
                        f'<link href="{safe_url}" color="#0D9488">'
                        f'{safe(label)} ↗</link>',
                        styles["SmallGrey"],
                    ))

        card = Table(
            [[content]],
            colWidths=[document.width],
        )

        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]))

        story.append(KeepTogether([card, Spacer(1, 9)]))

    # --------------------------------------------------
    # Header
    # --------------------------------------------------

    story.append(Paragraph(
        "YOUR PERSONAL TRAVEL PLAN",
        styles["Eyebrow"],
    ))

    story.append(Paragraph(
        f"✈ {safe(itinerary.destination)}",
        styles["TravelTitle"],
    ))

    story.append(Paragraph(
        f"{safe(_format_date(itinerary.start_date))} – "
        f"{safe(_format_date(itinerary.end_date))}",
        styles["Subtitle"],
    ))

    story.append(Paragraph(
        f"Timezone: {safe(itinerary.timezone)}",
        styles["SmallGrey"],
    ))

    minimum = itinerary.estimated_cost_total_minimum
    maximum = itinerary.estimated_cost_total_maximum

    if minimum is not None or maximum is not None:
        if minimum is not None and maximum is not None:
            cost = (
                _format_price(minimum)
                if minimum == maximum or minimum > maximum
                else f"{_format_price(minimum)}–{_format_price(maximum)}"
            )
        elif minimum is not None:
            cost = f"From {_format_price(minimum)}"
        else:
            cost = f"Up to {_format_price(maximum)}"

        story.append(Spacer(1, 8))
        story.append(Paragraph(
            f"<b>Estimated activities cost</b><br/>"
            f'<font size="16" color="#0D9488">'
            f'{safe(itinerary.currency or "")} {safe(cost)}'
            f'</font>',
            styles["ItemBodyCustom"],
        ))

        if itinerary.activity_costs_incomplete:
            paragraph(
                "Some activity prices are still unknown.",
                "SmallGrey",
            )

    story.append(Spacer(1, 12))
    story.append(
        Table(
            [[""]],
            colWidths=[document.width],
            rowHeights=[2],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), TEAL),
            ]),
        )
    )
    story.append(Spacer(1, 8))

    # --------------------------------------------------
    # Daily itinerary
    # --------------------------------------------------

    for day_number, day in enumerate(itinerary.days, start=1):
        story.append(Paragraph(
            f"DAY {day_number}  |  {safe(_format_date(day.date))}",
            styles["DayTitleCustom"],
        ))

        if day.summary:
            paragraph(day.summary, "DaySummaryCustom")

        for item in day.items:
            add_item_card(item)

    # --------------------------------------------------
    # Unscheduled activities
    # --------------------------------------------------

    priority_order = [
        Preference.ABSOLUTELY,
        Preference.SOUNDS_GOOD,
        Preference.MAYBE,
    ]

    if unscheduled_activities and any(unscheduled_activities.values()):
        story.append(Paragraph(
            "Selected Activities Not Scheduled",
            styles["SectionTitleCustom"],
        ))

        paragraph(
            "These activities were selected by you but could not "
            "be included in the generated itinerary.",
        )

        for preference in priority_order:
            activities = unscheduled_activities.get(preference, [])

            if not activities:
                continue

            preference_name = getattr(
                preference, "value", str(preference)
            )

            story.append(Paragraph(
                safe(preference_name),
                styles["SubsectionTitleCustom"],
            ))

            for activity in activities:
                paragraph(
                    f"<b>{safe(activity.name)}</b>",
                    "ItemTitleCustom",
                )

                if activity.category:
                    labeled("Category", activity.category)

                paragraph(activity.description)

                if activity.location:
                    labeled("Location", activity.location)

                add_link("Source", activity.source_url)

    # --------------------------------------------------
    # Planning notes
    # --------------------------------------------------

    if itinerary.warnings:
        story.append(Paragraph(
            "Planning Notes",
            styles["SectionTitleCustom"],
        ))

        for warning in itinerary.warnings:
            paragraph(f"• {warning}")

    document.build(story)

    return output_path
