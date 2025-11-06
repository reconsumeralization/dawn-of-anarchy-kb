import gettext
import logging
import os
from typing import Optional
from fastapi import Depends, Request

from src.middleware.locale_resolver import get_locale_from_state, DEFAULT_LOCALE

logger = logging.getLogger(__name__)

# Directory containing locale data
LOCALE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'locales'))
DEFAULT_DOMAIN = 'messages' # Matches the .po file name

# --- Gettext Initialization --- 
def get_translation(locale: str = DEFAULT_LOCALE, domain: str = DEFAULT_DOMAIN) -> gettext.GNUTranslations:
    """
    Retrieves the GNUTranslations object for the given locale and domain.
    Caches translations in memory for efficiency (gettext handles this internally).
    """
    try:
        # Use gettext.translation for proper fallback handling
        # If the exact locale (e.g., en_US) isn't found, it falls back to the base (en)
        t = gettext.translation(domain, localedir=LOCALE_DIR, languages=[locale], fallback=True)
        return t
    except FileNotFoundError:
        logger.warning(f"Locale data not found for locale '{locale}' in directory '{LOCALE_DIR}'. Falling back to NullTranslations.")
        # Fallback to NullTranslations which returns the original string
        return gettext.NullTranslations()
    except Exception as e:
        logger.error(f"Error loading translation for locale '{locale}': {e}", exc_info=True)
        return gettext.NullTranslations()

# --- Translation Functions --- 
def translate(text: str, locale: str, domain: str = DEFAULT_DOMAIN) -> str:
    """Translates a single string using the appropriate locale."""
    translations = get_translation(locale, domain)
    return translations.gettext(text)

def ntranslate(singular: str, plural: str, n: int, locale: str, domain: str = DEFAULT_DOMAIN) -> str:
    """Translates a potentially pluralized string."""
    translations = get_translation(locale, domain)
    return translations.ngettext(singular, plural, n)

# --- FastAPI Dependency for Translator --- 
class Translator:
    """Callable class to act as a FastAPI dependency for translations."""
    def __init__(self, locale: str = Depends(get_locale_from_state)):
        self.locale = locale
        self.translation = get_translation(locale)

    def __call__(self, text: str) -> str:
        """Translate text using the request's locale."""
        # Uses the translation object loaded during dependency creation
        return self.translation.gettext(text)

    def ngettext(self, singular: str, plural: str, n: int) -> str:
        """Translate plural forms using the request's locale."""
        return self.translation.ngettext(singular, plural, n)

# Helper function to get the dependency easily
def get_translator() -> Translator:
    """Provides the Translator dependency."""
    # This is just a placeholder, FastAPI uses the class directly with Depends
    # In actual endpoint: translator: Translator = Depends(Translator)
    pass 

# Example Usage in an endpoint:
# from fastapi import Depends
# from .localization import Translator
# 
# @router.get("/hello")
# async def read_hello(translator: Translator = Depends(Translator)):
#     message = translator("Hello, world!") # Uses the locale resolved by middleware
#     # Example with pluralization:
#     # items_count = 5 
#     # items_message = translator.ngettext("{count} item found", "{count} items found", items_count).format(count=items_count)
#     return {"message": message} 