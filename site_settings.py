"""
SITE SETTINGS — edit this file to change text, categories, states and links.
No other code needs to change when you edit these lists.
"""

SITE_NAME = "lens_n_liners"
SITE_TAGLINE = "Photography"
SITE_DESCRIPTION = (
    "From trips, treks and late nights across India: feathered neighbours, star-filled skies "
    "and far-off ridges, some straight off the card, some with a little work."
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


# ================= SHOP =================
# ✏️ Shop › Buy a photo: the ways a photo can be licensed (key: (title, short explanation, icon))
LICENSE_USES = {
    "Personal": ("Personal", "wallpaper, print it for your own wall, gifts", "home"),
    "Social": ("Social media / blog", "posts and articles, with credit to lens_n_liners", "share"),
    "Commercial": ("Commercial", "ads, products, websites, print runs", "business_center"),
}
# ✏️ The file they receive (key: (title, short explanation))
LICENSE_FILES = {
    "Web": ("Web size", "2048 px · screens & posts"),
    "Full": ("Full resolution", "original file · big prints"),
}
OFFER_MAX = 1000000            # ✏️ highest amount (₹) someone can type in
LICENSE_REQUESTS_PER_HOUR = 5  # ✏️ anti-spam limit per person

# ✏️ Shop › My gear: the types you can pick when adding gear, and the icons offered
GEAR_KINDS = ["Camera", "Lens", "Tripod / support", "Accessory"]
GEAR_ICONS = ["photo_camera", "camera_alt", "panorama_wide_angle", "center_focus_strong",
              "filter_center_focus", "flashlight_on", "backpack", "sd_card"]
# Amazon links must point to one of these (Amazon India + its short links)
AMAZON_HOSTS = ["amazon.in", "www.amazon.in", "amzn.to", "amzn.in", "www.amzn.to"]
AFFILIATE_DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases. Buying through these links costs you nothing extra."


# ================= COPYRIGHT & LEGAL PAGES =================
# ✏️ Shown in the footer of every page, in the photo viewer and inside every photo file.
COPYRIGHT_HOLDER = "lens_n_liners"
COPYRIGHT_TEXT = "© 2027 lens_n_liners · All rights reserved"
# ✏️ Used on the Terms and Privacy pages (templates/public/terms.html, privacy.html)
LEGAL_EFFECTIVE_DATE = "1 January 2027"
LEGAL_JURISDICTION = "Mumbai, Maharashtra"     # courts named in the Terms
SITE_URL = "https://lensnliners.in"            # your domain, used in the Terms and in share links
