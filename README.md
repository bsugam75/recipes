# Recipes
Static recipe site. Recipes live in `data/recipes/*.json` (photos in `data/photos`).
- Add from a URL: run the **Publish** workflow with a `url` and `category` (or use the iPhone Shortcut).
- Manage: `python tools/manage.py list|move|rename-category|delete|order`.
- The site is built and deployed by GitHub Actions on every push.
