# Vercel bundle-size reduction patch

This patch pins Python 3.12, removes training/test-only packages from the
runtime requirements, and excludes development-only files from Vercel upload.

## Vercel settings

Root Directory: `backend`
Framework Preset: `Python`
Build Command: leave default/empty
Output Directory: leave empty

Install Command (use this exact command):

```bash
pip install --no-cache-dir -r requirements.txt && pip uninstall -y opencv-contrib-python opencv-python opencv-python-headless opencv-contrib-python-headless && pip install --no-cache-dir --no-deps opencv-contrib-python-headless==4.11.0.86
```

The OpenCV replacement follows the existing repository deployment recipe.
Do not install both GUI and headless OpenCV distributions together.

## Important

- `pandas`, `scikit-learn`, and `pytest` were removed from runtime requirements
  because repository code uses them for preprocessing/training/tests, not for
  the production prediction request path. The deployed KNN model is loaded with
  `joblib`; NumPy remains required.
- Keep the trained `.pkl` model/scaler/imputer files required by
  `GesturePredictor`. Do not exclude those model assets.
- `.vercelignore` excludes tests, caches, notebooks, and training datasets.
  Review the patterns if your production inference depends on any excluded file.
- This is a size-reduction attempt, not a guarantee that the Vercel 500 MB
  function limit will be met. Check the next build's measured bundle size.
- If it remains above 500 MB, the reliable deployment architecture is:
  frontend on Vercel, Python AI/WebSocket backend on Render (or another
  persistent Python host). The existing server is stateful and designed to run
  as a long-lived WebSocket service; Vercel serverless execution is a poor fit
  for camera streaming and in-memory game sessions.
