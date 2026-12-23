"""What is working: views per clip and per type of moment, a winner only with enough clips, and only ever your own.
Runs against the code directly, with its own empty data folder: nothing is posted."""
import os, sys, tempfile, time
os.environ["PEAKCUT_DATA"] = tempfile.mkdtemp(prefix="pc-insights-"); os.environ["DATABASE_URL"] = ""
sys.path.insert(0, ".")
from studio import auth, creators, ctx, db, jobs, posting
db.init()
fails = []
def check(n, ok, x=""):
    print(("PASS " if ok else "FAIL ") + n + (f"  {x}" if x else "")); ok or fails.append(n)

a, _ = auth._create("a@example.com", "A", password_hash="x"); b, _ = auth._create("b@example.com", "B", password_hash="x")

def post(user, job, clip, views, account="acc1", days=1, status="posted"):
    posting._posts.append({"id": f"{clip}-{account}", "user": user.id, "job": job["id"], "clip": clip, "creator": job["creator"],
                           "account": account, "account_name": account, "platform": "youtube", "status": status, "title": clip,
                           "url": f"https://youtu.be/{clip}-{account}", "views": views, "error": None,
                           "due_at": time.time() - days * 86400, "posted_at": time.time() - days * 86400})

with ctx.as_user(a.id):
    c = creators.create({"name": "Streamer"})
    j = jobs.create({"type": "file", "path": "", "name": "v.mp4"}, {}, enqueue=False, creator=c["id"])
    for name in ("fail1", "fail2", "fail3", "funny1", "funny2", "funny3", "old1", "wait1"):
        j["clips"].append({"id": name, "status": "done", "category": name[:-1] if name[:-1] in ("fail", "funny") else "other"})
    jobs.save(j)

    r = posting.insights()
    check("nothing posted: empty, no winner", (r["posted"], r["counted"], r["winner"], r["top"], r["types"]) == (0, 0, "", [], []))

    post(a, j, "wait1", None)
    r = posting.insights()
    check("views not in yet: posted, but not counted as zero", (r["posted"], r["counted"]) == (1, 0))

    post(a, j, "fail1", 900); post(a, j, "fail2", 600); post(a, j, "funny1", 100); post(a, j, "funny2", 200); post(a, j, "funny3", 300)
    r = posting.insights()
    check("two clips of a type are too few to name a winner", r["winner"] == "")
    check("the best clips come first", [t["title"] for t in r["top"]] == ["fail1", "fail2", "funny3"])

    post(a, j, "fail3", 300)
    r = posting.insights()
    check("three clips each: the type with the best average wins", r["winner"] == "fail")
    check("...with the right averages", [(t["category"], t["clips"], t["average"]) for t in r["types"]] == [("fail", 3, 600), ("funny", 3, 200)])

    post(a, j, "fail1", 1100, account="acc2")
    r = posting.insights()
    check("one clip on two channels is one clip, views added up", (r["top"][0]["views"], r["counted"]) == (2000, 6))
    check("...linked to where it did best", r["top"][0]["url"].endswith("fail1-acc2"))

    post(a, j, "old1", 99999, days=20)
    check("a post older than 14 days is left out", posting.insights()["top"][0]["title"] == "fail1")
    check("the home page gets it too", posting.overview()["insights"]["winner"] == "fail")

with ctx.as_user(b.id):
    check("someone else sees none of it", posting.insights()["posted"] == 0)

print("\nall passed" if not fails else f"\n{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
