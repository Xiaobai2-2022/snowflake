# Knowledge Component Extraction User Prompt

Extract knowledge components from the current lecture slide.

## Course

{course_information}

## Lecture

{lecture_title}

## Current Slide

{current_slide_content_text}

## Rendered Slide Image

The attached image is the rendered version of the current slide.

Examine both the extracted text and the rendered image.

Pay particular attention to:
- Diagrams and visual representations.
- Mathematical expressions.
- Code formatting and indentation.
- Arrows, annotations, and highlighted elements.
- Spatial relationships between slide components.
- Information missing from the extracted text.

Use the rendered image to resolve formatting and layout ambiguities.

## Surrounding Slide Titles

{surrounding_slide_titles}

Use retrieve_slides if additional context is necessary.

Extract only knowledge components supported by the current slide.
