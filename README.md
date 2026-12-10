# LiveSoccerTV Scraper para OwnTV

Servicio intermedio en Python que extrae automáticamente los partidos y la cobertura completa de canales de TV (España e internacionales) de [LiveSoccerTV](https://www.livesoccertv.com/es/) y los publica en un JSON limpio (`partidos.json`) que OwnTV consume al instante.

## Despliegue 100 % gratis en GitHub Actions + GitHub Pages

1. Crea un repositorio público nuevo en GitHub (por ejemplo `livesoccertv-feed`).
2. Sube el contenido de esta carpeta (`livesoccertv-scraper/`) a la rama `main`:
   ```bash
   git init
   git branch -M main
   git add .
   git commit -m "Scraper inicial de LiveSoccerTV"
   git remote add origin https://github.com/TU_USUARIO/livesoccertv-feed.git
   git push -u origin main
   ```
3. En GitHub, ve a **Settings → Pages → Build and deployment → Source** y selecciona **GitHub Actions**.
4. Ve a la pestaña **Actions → Actualizar canales LiveSoccerTV → Run workflow** para ejecutar la primera generación al instante.
5. Tu feed quedará publicado en:
   ```text
   https://TU_USUARIO.github.io/livesoccertv-feed/partidos.json
   ```
   A partir de ahí, GitHub Actions lo actualizará automáticamente **cada 3 horas**.

## Conectar con OwnTV

Tienes dos opciones:

- **Sin recompilar el APK (desde la tele):** En OwnTV ve a **Ajustes → Deportes → URL de LiveSoccerTV** y pega tu URL `https://TU_USUARIO.github.io/livesoccertv-feed/partidos.json`.
- **Dejarla fija al compilar el APK:** Pasa `-Powntv.livesoccertvUrl=https://TU_USUARIO.github.io/livesoccertv-feed/partidos.json` (o la variable de entorno `LIVESOCCERTV_URL`) al compilar `OwnTV`.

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
