"""Commits a reviewed tour refresh run to your local checkout, under your own git name. It never pushes.

    python tools/video-tour/commit_tour_run.py RUN_ID              download the run's "tour-files" artifact with the gh CLI
    python tools/video-tour/commit_tour_run.py path/to/tour-files.zip   or use the artifact zip you downloaded yourself

Run it from the repository root, on the branch you want the tour on (usually an up-to-date main). It applies the run's
patch (both tours' MP4s and captions, the chapter times and dates in the two pages, the kits' timelines, snapshot and
script audio flags), refuses if those files have since changed in the same places (then rerun the workflow), then makes one commit and
prints it. Push when you're ready to publish.
"""
import json, os, shutil, subprocess, sys, tempfile, zipfile

ROOT = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True, check=True).stdout.strip()


def git(*a, check=True):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=check)


def main(arg):
    tmp = tempfile.mkdtemp(prefix='tour-run-')
    try:
        if os.path.isfile(arg):
            zipfile.ZipFile(arg).extractall(tmp)
        else:
            if not shutil.which('gh'): raise SystemExit('The gh CLI is not installed: download the "tour-files" artifact from the run page and pass the zip instead.')
            subprocess.run(['gh', 'run', 'download', arg, '-R', 'rpp5069-cpu/job-pipeline', '-n', 'tour-files', '-D', tmp], check=True)
        info = json.load(open(os.path.join(tmp, 'run-info.json')))
        patch = os.path.join(tmp, 'tour.patch')
        dirty = git('status', '--porcelain', '--', *info['paths']).stdout.strip()
        if dirty: raise SystemExit('These files have uncommitted changes; commit or stash them first:\n' + dirty)
        chk = git('apply', '--check', '--index', patch, check=False)
        if chk.returncode:
            raise SystemExit(f"The patch no longer applies here (the run was built on {info['base'][:7]}; these files have changed since):\n"
                             f"{chk.stderr.strip()}\nRun the workflow again from main and use the new run.")
        git('apply', '--index', patch)
        msg = f"Video tours: refresh both walkthroughs for the {info['tour_date']} site\n\nBuilt by tour refresh run {info['run_url']} from gh-pages {info['snapshot'][:7]} and reviewed before committing."
        git('commit', '-m', msg)
        print(git('log', '-1', '--stat', '--format=%h %an <%ae>%n%s').stdout)
        print('Committed locally. Nothing was pushed.')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    main(sys.argv[1])
