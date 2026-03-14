"""
markdown_export.py – Converts a Course object to a Markdown string.
"""

from typing import TYPE_CHECKING
from .models import Course

if TYPE_CHECKING:
    pass

def course_to_markdown(course: Course) -> str:
    """
    Renders a Course object into a single Markdown string.
    Includes:
      - Course title/topic and level
      - Lesson headings (##)
      - Section headings (###)
      - Section content as paragraphs
      - Quiz questions and answers as bullet lists
    """
    md_lines = []

    # Course Header
    md_lines.append(f"# {course.topic}")
    md_lines.append(f"**Level:** {course.level}")
    md_lines.append("")

    # Lessons
    for i, lesson in enumerate(course.lessons, start=1):
        md_lines.append(f"## Lesson {i}: {lesson.title}")
        md_lines.append(f"*{lesson.summary}*")
        md_lines.append("")

        if lesson.image_info:
            md_lines.append(f"![Diagram]({lesson.image_info})")
            md_lines.append("")

        # Sections
        for section in lesson.sections:
            md_lines.append(f"### {section.title}")
            md_lines.append(section.content)
            md_lines.append("")
        
        # Quiz
        if lesson.quiz:
            md_lines.append("### Quiz")
            for q_idx, q in enumerate(lesson.quiz, start=1):
                md_lines.append(f"{q_idx}. {q.question}")
                if q.options:
                    for opt in q.options:
                        md_lines.append(f"   - {opt}")
                if q.answer:
                    md_lines.append(f"   **Answer:** {q.answer}")
                md_lines.append("")
        
        # Separator (optional, makes it cleaner)
        md_lines.append("---")
        md_lines.append("")

    return "\n".join(md_lines)
