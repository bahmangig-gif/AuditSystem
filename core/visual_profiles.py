"""Built-in visual presets and complete application theme palettes."""

# Every preset supplies a full palette consumed by the centralized ttk theme
# layer, classic Tk widget reskinning, dialogs, tables, and navigation.
_BASE = {
    "ivory": "#F4F6F8", "surface": "#FFFFFF", "pastel_mint": "#E8F3EF",
    "pastel_sky": "#EAF2F5", "pastel_peach": "#F9EEE9", "pastel_lavender": "#F0EDF6",
    "pastel_rose": "#F9E9E9", "text": "#202B38", "muted": "#667482",
    "border": "#D9E0E6", "gray": "#E9EEF2", "navy": "#24364A",
    "navy_deep": "#1B2A3A", "navy_hover": "#31485F", "navy_selected": "#DCEDEF",
    "blue_primary": "#0F6B78", "blue_hover": "#0B5964", "blue_light": "#E8F2F3",
    "green": "#28745C", "green_light": "#E7F2EC", "success_bg": "#E7F2EC",
    "success_fg": "#21684F", "warning_bg": "#FFF4E5", "warning_fg": "#9A5B13",
    "danger_bg": "#FBEAEA", "danger_fg": "#A33B3B", "white": "#FFFFFF",
    "sidebar_text": "#F3F6F8", "sidebar_muted": "#B7C3CD", "sidebar_border": "#34495D",
}

def _palette(**overrides):
    result = dict(_BASE)
    result.update(overrides)
    return result

THEME_PALETTES = {
    "کلاسیک سازمانی": _palette(),
    "آبی حرفه‌ای": _palette(
        ivory="#F2F6FB", surface="#FFFFFF", pastel_mint="#E7F2F8", pastel_sky="#E7F0FA",
        pastel_peach="#F8EFE8", pastel_lavender="#EEF0F8", pastel_rose="#F8EAED",
        text="#1D2D40", muted="#63758A", border="#D4DFEA", gray="#E5ECF3",
        navy="#1F4268", navy_deep="#17365D", navy_hover="#28527F", navy_selected="#D8E8F7",
        blue_primary="#2878B5", blue_hover="#1F6398", blue_light="#E6F1FA",
        green="#28745C", green_light="#E7F2EC", success_bg="#E7F2EC", success_fg="#21684F",
        sidebar_text="#F4F8FC", sidebar_muted="#B9CBE0", sidebar_border="#31577E"),
    "سبز حسابرسی": _palette(
        ivory="#F2F7F4", surface="#FFFFFF", pastel_mint="#E4F1EA", pastel_sky="#E8F2ED",
        pastel_peach="#F8F0E8", pastel_lavender="#EEF0EA", pastel_rose="#F8EAEA",
        text="#20342D", muted="#65786F", border="#D5E2DA", gray="#E7EEE9",
        navy="#23483D", navy_deep="#183B35", navy_hover="#28594C", navy_selected="#D8EAE0",
        blue_primary="#27836D", blue_hover="#1E6C59", blue_light="#E5F2EC",
        green="#27836D", green_light="#E2F1E8", success_bg="#E2F1E8", success_fg="#21684F",
        sidebar_text="#F0F7F3", sidebar_muted="#B8D0C5", sidebar_border="#315A4E"),
    "روشن مینیمال": _palette(
        ivory="#F8FAFC", surface="#FFFFFF", pastel_mint="#EDF5F1", pastel_sky="#EEF4F8",
        pastel_peach="#FAF2ED", pastel_lavender="#F3F1F8", pastel_rose="#FAEEEE",
        text="#263746", muted="#71808D", border="#E1E7EC", gray="#F0F3F6",
        navy="#344B5E", navy_deep="#E8EEF3", navy_hover="#DCE6EE", navy_selected="#DCEAF3",
        blue_primary="#3977A8", blue_hover="#2D648F", blue_light="#EAF2F8",
        sidebar_text="#263746", sidebar_muted="#657887", sidebar_border="#D3DDE5"),
    "ذغالی مدرن": _palette(
        ivory="#151A21", surface="#1E252E", pastel_mint="#22332F", pastel_sky="#243341",
        pastel_peach="#382B24", pastel_lavender="#302A3D", pastel_rose="#38272D",
        text="#E6EDF3", muted="#9AA7B4", border="#33414F", gray="#2A333D",
        navy="#DCE7F0", navy_deep="#252A32", navy_hover="#343C47", navy_selected="#34495B",
        blue_primary="#D18B45", blue_hover="#B97836", blue_light="#3A3027",
        green="#58B58A", green_light="#1E3A31", success_bg="#1E3A31", success_fg="#7BD3A8",
        warning_bg="#3A2C16", warning_fg="#E8B45A", danger_bg="#3A2024", danger_fg="#F08A8A",
        white="#E6EDF3", sidebar_text="#F2F3F5", sidebar_muted="#AEB8C2", sidebar_border="#414A55"),
    "بنفش آرام": _palette(
        ivory="#F6F4F9", surface="#FFFFFF", pastel_mint="#EAF2EE", pastel_sky="#F0EDF7",
        pastel_peach="#F8EFEA", pastel_lavender="#EDE8F5", pastel_rose="#F8EAEE",
        text="#302B3D", muted="#756E83", border="#E0DAE9", gray="#EEEAF2",
        navy="#443B5D", navy_deep="#332D48", navy_hover="#4A4163", navy_selected="#E4DDF0",
        blue_primary="#8874B8", blue_hover="#705C9F", blue_light="#F0ECF7",
        green="#397B68", green_light="#E8F2ED", success_bg="#E8F2ED", success_fg="#28664F",
        sidebar_text="#F5F2FA", sidebar_muted="#C8BEDA", sidebar_border="#514766"),
}

BUILTIN_VISUAL_PROFILES = {
    "کلاسیک سازمانی": {"sidebar_width": 272, "nav_spacing": 2, "font_size": 10, "sidebar_bg": "#1B2A3A", "accent": "#0F6B78", "nav_text": "#F3F6F8", "orders": {}, "theme_name": "کلاسیک سازمانی"},
    "آبی حرفه‌ای": {"sidebar_width": 286, "nav_spacing": 4, "font_size": 10, "sidebar_bg": "#17365D", "accent": "#2878B5", "nav_text": "#F4F8FC", "orders": {}, "theme_name": "آبی حرفه‌ای"},
    "سبز حسابرسی": {"sidebar_width": 280, "nav_spacing": 3, "font_size": 10, "sidebar_bg": "#183B35", "accent": "#27836D", "nav_text": "#F0F7F3", "orders": {}, "theme_name": "سبز حسابرسی"},
    "روشن مینیمال": {"sidebar_width": 260, "nav_spacing": 6, "font_size": 10, "sidebar_bg": "#E8EEF3", "accent": "#3977A8", "nav_text": "#263746", "orders": {}, "theme_name": "روشن مینیمال"},
    "ذغالی مدرن": {"sidebar_width": 292, "nav_spacing": 4, "font_size": 10, "sidebar_bg": "#252A32", "accent": "#D18B45", "nav_text": "#F2F3F5", "orders": {}, "theme_name": "ذغالی مدرن"},
    "بنفش آرام": {"sidebar_width": 276, "nav_spacing": 5, "font_size": 10, "sidebar_bg": "#332D48", "accent": "#8874B8", "nav_text": "#F5F2FA", "orders": {}, "theme_name": "بنفش آرام"},
}

def merge_visual_profiles(saved_profiles):
    """Return immutable built-ins plus valid user profiles."""
    merged = {name: dict(settings) for name, settings in BUILTIN_VISUAL_PROFILES.items()}
    if isinstance(saved_profiles, dict):
        for name, settings in saved_profiles.items():
            if isinstance(name, str) and name.strip() and name not in BUILTIN_VISUAL_PROFILES and isinstance(settings, dict):
                merged[name] = dict(settings)
    return merged

def user_visual_profiles(profiles):
    """Strip built-in presets before persisting user profiles."""
    if not isinstance(profiles, dict):
        return {}
    return {name: settings for name, settings in profiles.items()
            if name not in BUILTIN_VISUAL_PROFILES and isinstance(settings, dict)}
