"""
SITE SETTINGS — edit this file to change text, categories, states and links.
No other code needs to change when you edit these lists.
"""

SITE_NAME = "xkelet0n"
SITE_TAGLINE = "Photography"
SITE_DESCRIPTION = (
    "Himalayan landscapes, night skies and wildlife from across India, "
    "photographed by xkelet0n."
)

# Photo categories shown on the Categories page and in the upload form.
# To add a new one, just add it to this list.
CATEGORIES = ["Wildlife", "Astro", "Landscape", "Mountain", "Abstract"]

# States and Union Territories (used by the upload form and the map).
STATES = [
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam",
    "Bihar", "Chandigarh", "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
    "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh",
    "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha",
    "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
]

TRIP_STATUSES = ["Upcoming", "Ongoing", "Completed"]

# ✏️ Social links in the top-right corner of every page.
# Leave a value empty ("") to hide that icon. To add YouTube or Facebook later,
# just paste the link between the quotes — the icons are already built in.
SOCIAL_LINKS = {
    "instagram": "https://www.instagram.com/lens_n_liners/",
    "youtube": "",
    "facebook": "",
}

# ✏️ "Contact" panel (top right). Leave CONTACT_EMAIL empty to hide your email address;
# visitors can still send you messages through the form (you read them at Admin → Inbox).
CONTACT_EMAIL = ""
CONTACT_NOTE = "Questions, prints, collaborations or just a hello — I read every message."
# The choices at the top of the feedback form
FEEDBACK_TYPES = ["Feedback", "Question", "Work together"]

# ✏️ Longest comment / message allowed (characters)
COMMENT_MAX_LENGTH = 500
FEEDBACK_MAX_LENGTH = 1500

# How many photos appear in the "Recent Work" slider on the home page.
RECENT_PHOTOS_COUNT = 8

# Image sizes (pixels on the longest side) created automatically on upload.
WEB_IMAGE_SIZE = 2400     # used for full-screen viewing and the puzzle
THUMB_IMAGE_SIZE = 900    # used for grids and sliders
