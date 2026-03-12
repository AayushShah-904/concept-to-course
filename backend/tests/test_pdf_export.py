import pytest
import os
from app.models import Course, Lesson, Section, QuizQuestion
from app.markdown_export import course_to_markdown
from app.pdf_export import markdown_file_to_pdf_bytes

def create_dummy_course() -> Course:
    return Course(
        id="test-course-id",
        topic="Test Python PDF",
        level="beginner",
        num_lessons=1,
        lessons=[
            Lesson(
                title="Introduction",
                summary="A short intro.",
                sections=[
                    Section(title="What is Python?", content="Python is great.")
                ],
                quiz=[
                    QuizQuestion(question="Is Python great?", options=["Yes", "No"], answer="Yes")
                ]
            )
        ]
    )

def test_course_to_markdown():
    course = create_dummy_course()
    md_content = course_to_markdown(course)
    
    assert "# Test Python PDF" in md_content
    assert "**Level:** beginner" in md_content
    assert "## Lesson 1: Introduction" in md_content
    assert "### What is Python?" in md_content
    assert "Python is great." in md_content
    assert "1. Is Python great?" in md_content

@pytest.mark.asyncio
async def test_markdown_to_pdf_bytes(tmp_path):
    # Setup dummy markdown file
    md_file = tmp_path / "test.md"
    md_content = "# Hello PDF\n\nThis is a *test*."
    md_file.write_text(md_content, encoding="utf-8")
    
    # Convert to PDF
    pdf_bytes = await markdown_file_to_pdf_bytes(str(md_file))
    
    # Check if it starts with PDF magic number
    assert pdf_bytes.startswith(b"%PDF-")
