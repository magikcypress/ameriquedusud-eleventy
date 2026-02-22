#!/usr/bin/env python3
"""Convert SPIP articles JSON to Eleventy markdown files."""

import json
import re
import os
from datetime import datetime

# Load data
with open('/tmp/spip_ads_articles.json', 'r') as f:
    articles = json.load(f)

with open('/tmp/spip_ads_images.json', 'r') as f:
    images = json.load(f)

# Build image lookup: doc_id -> {fichier, titre}
img_by_id = {}
for img in images:
    img_by_id[img['id_document']] = img

# Build article_id -> [images] mapping
article_images = {}
for img in images:
    aid = img['article_id']
    if aid not in article_images:
        article_images[aid] = []
    article_images[aid].append(img)

def slugify(text):
    """Create URL-friendly slug from text."""
    text = text.lower().strip()
    # Replace accented chars
    replacements = {
        'à': 'a', 'â': 'a', 'ä': 'a', 'á': 'a',
        'è': 'e', 'ê': 'e', 'ë': 'e', 'é': 'e',
        'ì': 'i', 'î': 'i', 'ï': 'i', 'í': 'i',
        'ò': 'o', 'ô': 'o', 'ö': 'o', 'ó': 'o',
        'ù': 'u', 'û': 'u', 'ü': 'u', 'ú': 'u',
        'ñ': 'n', 'ç': 'c', 'ý': 'y',
        "'": '', "'": '', "°": '', "?": '', "!": '',
        ",": '', ".": '', ":": '', ";": '',
        "«": '', "»": '', '"': '', '"': '', '"': '',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # Replace non-alphanumeric with hyphens
    text = re.sub(r'[^a-z0-9]+', '-', text)
    text = text.strip('-')
    # Collapse multiple hyphens
    text = re.sub(r'-+', '-', text)
    return text[:80]

def convert_spip_to_markdown(text, article_id):
    """Convert SPIP markup to markdown."""
    if not text:
        return ''

    # Remove \r
    text = text.replace('\r\n', '\n').replace('\r', '\n')

    # Remove SPIP title repetition {{{...}}} (we use frontmatter title)
    text = re.sub(r'\{\{\{[^}]+\}\}\}\s*\n*', '', text)

    # Bold: {{text}} -> **text**
    text = re.sub(r'\{\{(.+?)\}\}', r'**\1**', text)

    # Italic: {text} -> *text*
    text = re.sub(r'\{(.+?)\}', r'*\1*', text)

    # Links: [text->url] -> [text](url)
    # Handle internal SPIP links like [text->artNN]
    def replace_link(m):
        label = m.group(1)
        url = m.group(2)
        if url.startswith('art'):
            # Internal article link - just use label
            return label
        if url.startswith('http://ameriquedusud.rouquin.me/'):
            return label
        return f'[{label}]({url})'
    text = re.sub(r'\[([^]]+)->([^\]]+)\]', replace_link, text)

    # Images: <imgNN|center> -> ![title](/img/filename.jpg)
    def replace_image(m):
        doc_id = int(m.group(1))
        if doc_id in img_by_id:
            img = img_by_id[doc_id]
            fichier = img['fichier']
            titre = img.get('titre', '')
            # Images are in jpg/ subfolder in SPIP, we flatten to /img/
            filename = os.path.basename(fichier)
            return f'![{titre}](/img/{filename})'
        return ''
    text = re.sub(r'<img(\d+)\|[^>]*>', replace_image, text)

    # KML map tag - skip it
    text = re.sub(r'<carte_gis\|[^>]*>', '', text)

    # Clean up multiple blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text.strip()

# Output directory
blog_dir = '/Users/cyp/Documents/work/Claude/ameriquedusud-eleventy/content/blog'
os.makedirs(blog_dir, exist_ok=True)

# Process articles
for i, article in enumerate(articles):
    aid = article['id_article']
    titre = article['titre']
    date_str = article['date']
    texte = article['texte']

    # Parse date
    dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')

    # Skip "Qui suis-je?" (id=1) - it becomes about.md
    if aid == 1:
        about_text = convert_spip_to_markdown(texte, aid)
        about_path = '/Users/cyp/Documents/work/Claude/ameriquedusud-eleventy/content/about.md'
        with open(about_path, 'w') as f:
            f.write(f'''---
layout: layouts/base.njk
title: "Qui suis-je ?"
---

# Qui suis-je ?

{about_text}
''')
        print(f"  About page written")
        continue

    # Skip "Mon parcours" (id=45) - KML map, no images
    if aid == 45:
        md_content = convert_spip_to_markdown(texte, aid)
        slug = slugify(titre)
        safe_title = titre.replace('"', '\\"')
        filepath = os.path.join(blog_dir, f'{slug}.md')
        with open(filepath, 'w') as f:
            f.write(f'---\ntitle: "{safe_title}"\ndate: {dt.strftime("%Y-%m-%dT%H:%M:%S")}\nlayout: layouts/post.njk\n---\n\n{md_content}\n')
        print(f"  {titre} -> {slug}.md")
        continue

    # Convert content
    md_content = convert_spip_to_markdown(texte, aid)

    slug = slugify(titre)
    # Handle duplicate slugs
    if os.path.exists(os.path.join(blog_dir, f'{slug}.md')):
        slug = slug + '-2'

    safe_title = titre.replace('"', '\\"')
    filepath = os.path.join(blog_dir, f'{slug}.md')
    with open(filepath, 'w') as f:
        f.write(f'---\ntitle: "{safe_title}"\ndate: {dt.strftime("%Y-%m-%dT%H:%M:%S")}\nlayout: layouts/post.njk\n---\n\n{md_content}\n')
    print(f"  {titre} -> {slug}.md")

print(f"\nDone! {len(articles)} articles converted.")
