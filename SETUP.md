# Setup & Customization — `puzzlecracker18/puzzlecracker18`

This repo powers your self-updating neofetch-style GitHub profile card with **The Plague Physician** micro-ASCII artwork (`dark_mode.svg` default + `light_mode.svg` auto-switch for GitHub light-theme viewers).

## 1. Edit any line on your card
Open `today.py` and edit the `PROFILE_SECTIONS` dictionary at the top:
- Update `LinkedIn`, `IDE`, `Kernel`, `Languages.*`, or `Hobbies.Software` anytime.

## 2. Publish to GitHub
Create a **public** repository named **`puzzlecracker18`** under your account (`github.com/puzzlecracker18/puzzlecracker18`), then push this folder:

```bash
git init -b main
git add .
git commit -m "feat: add Plague Physician neofetch profile card"
git remote add origin https://github.com/puzzlecracker18/puzzlecracker18.git
git push -u origin main
```

## 3. Enable daily auto-updates (including private repos like `Labs`)
GitHub Actions runs `.github/workflows/main.yml` every day at **00:00 UTC (05:30 AM IST)** using the built-in `GITHUB_TOKEN` (which counts **public** repos automatically without exposing anything private).

To include **private repo counts & commit LoC** (like `Labs`, strictly as aggregate numbers — zero repo names or contents are ever shown):
1. Create a classic Personal Access Token at **GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)** with the **`repo`** scope.
2. Add it in your `puzzlecracker18/puzzlecracker18` repo under **Settings → Secrets and variables → Actions → New repository secret**:
   - Name: `ACCESS_TOKEN`
   - Value: your PAT
3. Open the **Actions** tab → **Update GitHub Profile Card** → **Run workflow**.

## 4. Test locally
```bash
pip install -r requirements.txt
$env:GITHUB_TOKEN = (gh auth token)
python today.py
```
