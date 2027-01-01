# Install Midnight Protocol

## 1. Create or use your real profile repository

GitHub displays the root README of a public repository named exactly like your username. For this profile that means **AnishChoudhary01/AnishChoudhary01**.

- If it already exists, clone it and back up the current README and assets before replacing anything.
- Otherwise, create a public repository named `AnishChoudhary01` on GitHub, optionally initialize it with a README, and clone it.
- Extract this archive and copy the **contents** of the `midnight-protocol` folder to the root of that repository, including the hidden `.github` directory. Do not nest the README inside another folder.

## 2. Publish

From inside your cloned repository, review the changes, then run:

```bash
git add README.md SETUP.md assets scripts tests .github/workflows/activity.yml .gitignore
git commit -m "feat: launch Midnight Protocol profile"
git push
```

Visit https://github.com/AnishChoudhary01 to see the profile. You do not need to change your profile picture or host any servers.

## 3. Sync real activity

1. Open the profile repository → **Actions**.
2. Enable workflows if prompted.
3. Select **Midnight Protocol — refresh activity** → **Run workflow** on the default branch.
4. After the run succeeds, refresh your profile to see the lifetime streak statistics, most used languages, and rolling contribution calendar.

The workflow uses the automatically issued repository `GITHUB_TOKEN` and requests repository contents write permission to commit the activity assets. It runs daily at 02:37 UTC, on manual request, and when its code or workflow changes. It skips non-default branches.

If a run is blocked by repository or organization policy, check Settings → Actions → General and the branch rules. If GraphQL rejects the repository token, optionally create a minimally scoped dedicated token permitted to read the intended GitHub user data, save it as a repository Actions secret (for example `PROFILE_READ_TOKEN`), and change only the token reference in the **Generate activity** step. Never paste tokens in a README or commit them. The push still uses the checkout token and requires permission. A failed API request leaves the last good committed data intact.

GitHub's hosted renderer may cache SVGs briefly. If animations are disabled or unsupported, the underlying artwork and calendar remain visible. Reduced-motion CSS hides the moving decorative elements in supporting viewers. No JavaScript or external dependencies are required.

## 4. Customize the projects

I couldn't independently verify exact repository slugs for all three projects. The cards therefore point to filtered repository searches on your account rather than guessed repository names. Once you know the exact public URLs, replace the three image-link targets in README.md. If a project is private, link to an authorized public demo or leave the search link.

The technical list describes experience rather than claiming proficiency levels. Review the current-focus sentence and any project wording before publishing.

## 5. Regenerate the assets

The art is hand-built in SVG; no fonts, external images or hosted widgets need to be installed. The original artwork uses the profile picture's colour and comic-noir atmosphere, not its character. It does not ship the uploaded picture.

```bash
python3 scripts/build_art.py
python3 -m unittest discover -s tests -v
```

To manually regenerate the activity assets, supply an authorized GitHub API token in the environment and run:

```bash
python3 scripts/update_activity.py --user AnishChoudhary01
```

Don't render sample data into the published repository. Tests exercise the renderer in memory only. The initialization command is intentionally guarded against overwriting existing statistics.

### What the numbers mean

- **Total contributions** sums the daily counts GitHub returns from account creation through the current UTC date. The updater fetches nonoverlapping annual ranges and counts each calendar date once.
- **Current and longest streaks** count consecutive dates with at least one contribution across the full available history, including year boundaries. The current streak can end yesterday while the current UTC day is still open.
- **Most used languages** measures detected source bytes in owned public repositories, excluding forks and Jupyter Notebook. Other combines the languages outside the top six.
- The contribution calendar uses GitHub's separate rolling annual range.
- The calendar gives equal daily counts the same violet shade. The courier moves above the grid and docks without covering any cells.
- Private contribution visibility follows GitHub account and token permissions; only use visibility you're comfortable publishing.
- Updates are dated UTC; scheduled publication can be delayed by GitHub, and scheduled workflows in inactive public repositories may be disabled by GitHub.

Official references: [profile README](https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme) · [GraphQL user schema](https://docs.github.com/en/graphql/reference/users).
