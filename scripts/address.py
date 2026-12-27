"""The address of the site, for every page and file that has to name it. It is in data/site.json and nowhere else in the code, so a new domain is one change (scripts/move_site.py):

address  where the site is, without a / at the end
before   the hosts that the site had before, and www. of its own: their pages lead to the address (scripts/forward.py). scripts/move_site.py fills it in
google   the code that Google Search Console gives to prove whose site it is (the content of its "HTML tag"), or null. It goes on the start page
"""
import json, os

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'site.json'), encoding='utf8') as f: _site = json.load(f)
SITE, BEFORE, GOOGLE = _site['address'], _site['before'], _site['google']
assert SITE.startswith('https://') and not SITE.endswith('/') and SITE.removeprefix('https://') not in BEFORE
