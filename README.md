# Guía Deportiva JSON Feed

Servicio en Python que recopila horarios de partidos de fútbol y su programación informativa de televisión por país, generando un archivo JSON (`partidos.json`) actualizado periódicamente.

> **Nota:** Este proyecto únicamente ofrece información de horarios y guía de programación (sin enlaces de vídeo ni retransmisiones).

## Despliegue en GitHub Actions + GitHub Pages

1. Crea un repositorio en GitHub y sube el contenido del proyecto a la rama `main`.
2. En GitHub, ve a **Settings → Pages → Build and deployment → Source** y selecciona **GitHub Actions**.
3. Ve a la pestaña **Actions → Run workflow** para ejecutar la primera generación.
4. El archivo JSON quedará disponible en:
   ```text
   https://TU_USUARIO.github.io/TU_REPO/partidos.json
   ```
   A partir de ahí, GitHub Actions lo actualizará automáticamente **cada 3 horas**.

## Ejecución local / VPS (opcional)

```bash
pip install -r requirements.txt
python scraper.py --days 3 --max-matches 200 --compact --output docs/partidos.json
```

Si prefieres servirlo con FastAPI en un NAS o VPS:

```bash
pip install fastapi uvicorn
uvicorn server:app --host 0.0.0.0 --port 8080
```
