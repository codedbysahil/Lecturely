"""
Lecturely — YouTube lecture scraper
Searches YouTube for each chapter, scores videos using engagement stats,
and prints a ready-to-paste DATA array for index.html
"""

import requests
import json
import time
import re

from config import YOUTUBE_API_KEY

BASE = "https://www.googleapis.com/youtube/v3"

SYLLABUS = [
    (10, "science",  1,  "Chemical reactions and equations",         "class 10 chemical reactions equations CBSE"),
    (10, "science",  2,  "Acids, bases and salts",                   "class 10 acids bases salts CBSE"),
    (10, "science",  3,  "Metals and non-metals",                    "class 10 metals non-metals CBSE"),
    (10, "science",  4,  "Carbon and its compounds",                 "class 10 carbon compounds CBSE"),
    (10, "science",  6,  "Life processes",                           "class 10 life processes CBSE"),
    (10, "science",  8,  "How do organisms reproduce",               "class 10 reproduction organisms CBSE"),
    (10, "science", 10,  "Light — reflection and refraction",        "class 10 light reflection refraction CBSE"),
    (10, "science", 11,  "Human eye and colourful world",            "class 10 human eye colourful world CBSE"),
    (10, "science", 12,  "Electricity",                              "class 10 electricity CBSE full chapter"),
    (10, "science", 13,  "Magnetic effects of electric current",     "class 10 magnetic effects electric current CBSE"),
    (10, "maths",   1,  "Real numbers",                              "class 10 real numbers CBSE maths"),
    (10, "maths",   2,  "Polynomials",                               "class 10 polynomials CBSE maths"),
    (10, "maths",   3,  "Pair of linear equations in two variables", "class 10 linear equations two variables CBSE"),
    (10, "maths",   4,  "Quadratic equations",                       "class 10 quadratic equations CBSE maths"),
    (10, "maths",   5,  "Arithmetic progressions",                   "class 10 arithmetic progressions CBSE"),
    (10, "maths",   6,  "Triangles",                                  "class 10 triangles CBSE maths"),
    (10, "maths",   8,  "Introduction to trigonometry",              "class 10 trigonometry CBSE maths"),
    (10, "maths",  10,  "Circles",                                    "class 10 circles CBSE maths"),
    (10, "maths",  12,  "Areas related to circles",                  "class 10 areas related circles CBSE"),
    (10, "maths",  13,  "Surface areas and volumes",                 "class 10 surface areas volumes CBSE"),
    (12, "physics",  1,  "Electric charges and fields",              "class 12 electric charges fields CBSE physics"),
    (12, "physics",  2,  "Electrostatic potential and capacitance",  "class 12 electrostatic potential capacitance CBSE"),
    (12, "physics",  3,  "Current electricity",                      "class 12 current electricity CBSE physics"),
    (12, "physics",  4,  "Moving charges and magnetism",             "class 12 moving charges magnetism CBSE"),
    (12, "physics",  6,  "Electromagnetic induction",                "class 12 electromagnetic induction CBSE"),
    (12, "physics",  7,  "Alternating current",                      "class 12 alternating current CBSE physics"),
    (12, "physics",  9,  "Ray optics and optical instruments",       "class 12 ray optics CBSE physics"),
    (12, "physics", 12,  "Atoms",                                    "class 12 atoms CBSE physics"),
    (12, "physics", 13,  "Nuclei",                                   "class 12 nuclei CBSE physics"),
    (12, "maths",   1,  "Relations and functions",                   "class 12 relations functions CBSE maths"),
    (12, "maths",   2,  "Inverse trigonometric functions",           "class 12 inverse trigonometric functions CBSE"),
    (12, "maths",   3,  "Matrices",                                  "class 12 matrices CBSE maths"),
    (12, "maths",   4,  "Determinants",                              "class 12 determinants CBSE maths"),
    (12, "maths",   5,  "Continuity and differentiability",          "class 12 continuity differentiability CBSE"),
    (12, "maths",   6,  "Application of derivatives",               "class 12 application derivatives CBSE maths"),
    (12, "maths",   7,  "Integrals",                                 "class 12 integrals CBSE maths"),
    (12, "maths",   8,  "Application of integrals",                 "class 12 application integrals CBSE maths"),
    (12, "maths",  10,  "Vector algebra",                            "class 12 vector algebra CBSE maths"),
    (12, "maths",  11,  "Three dimensional geometry",               "class 12 three dimensional geometry CBSE"),
    (12, "maths",  13,  "Probability",                               "class 12 probability CBSE maths"),
]

TRUSTED_CHANNELS = [
    "physics wallah", "pw", "vedantu", "khan academy",
    "magnet brains", "unacademy", "doubtnut",
    "cbse", "ncert", "maths by amiya"
]

def score_video(video):
    views         = video.get("views", 0)
    likes         = video.get("likes", 0)
    channel       = video.get("channel", "").lower()
    duration_secs = video.get("duration_secs", 0)

    score = 5.0

    if   views > 1_000_000: score += 2.0
    elif views >   500_000: score += 1.5
    elif views >   100_000: score += 1.0
    elif views >    50_000: score += 0.5

    if views > 0:
        ratio = likes / views
        if   ratio > 0.06: score += 1.5
        elif ratio > 0.04: score += 1.0
        elif ratio > 0.02: score += 0.5

    if any(tc in channel for tc in TRUSTED_CHANNELS):
        score += 1.0

    if 900 <= duration_secs <= 7200:
        score += 0.5

    return round(min(score, 10.0), 1)

def guess_tags(title):
    t = title.lower()
    tags = []
    if any(w in t for w in ["revision","one shot","oneshot","quick","short","last minute","recap","summary"]): tags.append("revision")
    if any(w in t for w in ["concept","explained","explanation","full chapter","complete","basics","introduction","theory"]): tags.append("concepts")
    if any(w in t for w in ["numerical","numericals","problem","questions","pyq","practice","exercise","solutions"]): tags.append("numericals")
    if not tags: tags.append("concepts")
    return tags

def parse_duration(iso):
    h = re.search(r'(\d+)H', iso)
    m = re.search(r'(\d+)M', iso)
    s = re.search(r'(\d+)S', iso)
    total = 0
    if h: total += int(h.group(1)) * 3600
    if m: total += int(m.group(1)) * 60
    if s: total += int(s.group(1))
    return total

def format_duration(secs):
    h = secs // 3600
    m = (secs % 3600) // 60
    s = secs % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

def search_videos(query, max_results=4):
    print(f"  Searching: {query}")

    r = requests.get(f"{BASE}/search", params={
        "part": "snippet", "q": query, "type": "video",
        "maxResults": max_results, "relevanceLanguage": "en",
        "key": YOUTUBE_API_KEY,
    })

    if r.status_code != 200:
        print(f"  ERROR {r.status_code}: {r.text[:200]}")
        return []

    items = r.json().get("items", [])
    if not items:
        return []

    video_ids = [item["id"]["videoId"] for item in items]

    r2 = requests.get(f"{BASE}/videos", params={
        "part": "statistics,contentDetails,snippet",
        "id": ",".join(video_ids),
        "key": YOUTUBE_API_KEY,
    })

    if r2.status_code != 200:
        print(f"  ERROR fetching stats: {r2.status_code}")
        return []

    videos = []
    for item in r2.json().get("items", []):
        stats   = item.get("statistics", {})
        details = item.get("contentDetails", {})
        snippet = item.get("snippet", {})

        duration_secs = parse_duration(details.get("duration", "PT0S"))
        if duration_secs < 300:
            continue

        video = {
            "videoId":       item["id"],
            "title":         snippet.get("title", ""),
            "channel":       snippet.get("channelTitle", ""),
            "views":         int(stats.get("viewCount", 0)),
            "likes":         int(stats.get("likeCount", 0)),
            "duration_secs": duration_secs,
            "duration":      format_duration(duration_secs),
        }
        video["tags"]  = guess_tags(video["title"])
        video["score"] = score_video(video)
        videos.append(video)

    return videos

def main():
    print("Lecturely scraper starting...\n")
    all_videos = []
    failed = []

    for (cls, subject, chapter_num, chapter_title, query) in SYLLABUS:
        print(f"Class {cls} · {subject.capitalize()} · Ch {chapter_num}: {chapter_title}")
        try:
            videos = search_videos(query, max_results=4)
            print(f"  Found {len(videos)} valid videos")
            for v in videos:
                v["class"]        = cls
                v["subject"]      = subject
                v["chapter"]      = chapter_num
                v["chapterTitle"] = chapter_title
                all_videos.append(v)
        except Exception as e:
            print(f"  FAILED: {e}")
            failed.append((cls, subject, chapter_num))
        time.sleep(0.5)

    print(f"\nDone. {len(all_videos)} videos across {len(SYLLABUS)} chapters.")
    if failed:
        print(f"Failed: {failed}")

    # Write output to a file so you don't lose it
    with open("data_output.txt", "w", encoding="utf-8") as f:
        f.write("const DATA = [\n")
        for v in all_videos:
            tags_str = json.dumps(v["tags"])
            title_safe   = v['title'].replace("'", "\\'")
            channel_safe = v['channel'].replace("'", "\\'")
            f.write(f"  {{ class:{v['class']}, subject:'{v['subject']}', chapter:{v['chapter']}, chapterTitle:'{v['chapterTitle']}',\n")
            f.write(f"    title:'{title_safe}', channel:'{channel_safe}', videoId:'{v['videoId']}', duration:'{v['duration']}',\n")
            f.write(f"    tags:{tags_str}, score:{v['score']} }},\n")
        f.write("];\n")

    print("\nOutput saved to data_output.txt — open it and paste the contents into index.html")

if __name__ == "__main__":
    main()
