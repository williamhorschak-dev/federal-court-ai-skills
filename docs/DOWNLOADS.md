# Get one preview skill

You can read the [two Wisconsin complaint packet maps](../skills/federal-complaint-wi/references/complaint-outline.md) and [lawyer referral services and directories](../skills/federal-complaint-wi/references/find-a-lawyer.md) directly on GitHub. You can do both without installing a skill or sharing case details. Both links open the files as they are on `main` now. The preview was first published on November 30, 2026, and its files have changed since. The [commit history](https://github.com/williamhorschak-dev/federal-court-ai-skills/commits/main) lists each change.

1. To get the files, open the [repository home page](https://github.com/williamhorschak-dev/federal-court-ai-skills). Above the file list, choose **Code**, then **Download ZIP**. This downloads the whole current `main` branch. You can also [download the November 30 source ZIP](https://github.com/williamhorschak-dev/federal-court-ai-skills/archive/1cc4776d8a2a0bf5ab4a93ef57baea3d4fa91858.zip) for that exact edition.
2. Extract the archive, open the repository folder inside it, then open `skills/`. Choose one of the three folders below. Copy the entire chosen folder, including `SKILL.md`, its references, license, notice and file manifest.
3. Follow your AI host's instructions for loading a local skill folder. If you use the examples as a check, compare the answer with the expected text. The one-paragraph writing example has no real-host performance measurement.

- **federal-civil-filings** has the national forms lookup and the two Wisconsin districts' forms and clerk information.
- **federal-civil-filings-wi** has the Wisconsin forms lookup and clerk information.
- **federal-complaint-wi** has the two Wisconsin packet maps, lawyer referral services and directories by location and instructions for copying one paragraph in the reader's words.

If the maintainer posts a preview on this repository's Releases page, choose the ZIP for one skill and the matching SHA256SUMS.txt from that same preview. GitHub's automatic source archives contain the whole repository. A validation run produces three separate workflow artifacts. Each wraps a skill ZIP and a one-file checksum list. An artifact is a different download from a posted preview.

Put the chosen skill ZIP and checksum list in an empty directory. Run the following from that directory. The examples select federal-complaint-wi.zip. Substitute the exact name of your chosen ZIP.

On Linux or macOS, use a POSIX shell:

```sh
(
  set -eu
  zip=federal-complaint-wi.zip
  expected=$(awk -v name="$zip" '{sub(/\r$/, "")} length($1)==64 && $1 !~ /[^0-9a-f]/ && ($0 == $1 "  " name || $0 == $1 " *" name) {print $1; n++} END {if (n != 1) exit 1}' SHA256SUMS.txt)
  if command -v sha256sum >/dev/null 2>&1; then
    result=$(sha256sum "$zip")
  else
    result=$(shasum -a 256 "$zip")
  fi
  [ "${result%% *}" = "$expected" ] || { echo "Checksum mismatch for $zip" >&2; exit 1; }
  echo "Verified $zip"
)
```

In PowerShell:

```powershell
$zip = 'federal-complaint-wi.zip'
$pattern = '^([0-9a-f]{64}) [ *]' + [regex]::Escape($zip) + '$'
$rows = @(Get-Content -LiteralPath SHA256SUMS.txt -ErrorAction Stop | Where-Object { $_ -cmatch $pattern })
if ($rows.Count -ne 1) { throw "Expected one checksum for $zip" }
$actual = (Get-FileHash -LiteralPath $zip -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
if ($rows[0].Substring(0, 64) -cne $actual) { throw "Checksum mismatch for $zip" }
"Verified $zip"
```

Continue only after you see Verified and the correct filename. Unpack that ZIP in a separate empty directory. Its top-level folder is the skill. The comparison detects a difference from the checksum list you obtained. Obtain both files from the maintainer's repository.

The national skill refers to PR 39 in the private development repository. The public evidence for its five statements is docs/adopted-national-statements.json in this repository. A host can use the statements only when trusted local installation information identifies the copy as the maintainer-merged edition or its successor. Use that designation only when the maintainer identifies the precise public revision or package as carrying that edition. The maintainer has identified none: no page of this repository designates a public revision or package. Leave the designation unset for any copy you get here. The forms lookup still works, and you can read the five statements and their sources yourself in [national-forms.md](../skills/federal-civil-filings/references/national-forms.md).
