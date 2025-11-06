# Localization Strategy

This document outlines the strategy for internationalization (i18n) and localization (l10n) within the application.

## Goals

*   Support multiple languages for UI elements and API responses.
*   Handle regional formatting for dates, times, numbers, and currencies.
*   Localize user-generated or entity-specific data (e.g., product descriptions).
*   Provide a clear workflow for managing translations.

## Core Components

1.  **Locale Resolution (`@src/middleware/locale_resolver.py`)**
    *   **Strategy:** The user's locale is determined with the following priority:
        1.  User Profile Setting (e.g., `user.preferred_locale`) if the user is authenticated and has a preference set within `SUPPORTED_LOCALES`.
        2.  `Accept-Language` HTTP header sent by the browser/client.
        3.  Default locale (`DEFAULT_LOCALE`, e.g., "en").
    *   **Middleware:** `LocaleMiddleware` resolves the locale for each request and stores it in `request.state.request_locale`.
    *   **Dependency:** `get_locale_from_state(request: Request)` provides easy access to the resolved locale in endpoints/other dependencies.

2.  **Translation Management**
    *   **Format:** GNU Gettext (`.po` files) is used for managing translatable strings.
    *   **Library:** `python-gettext` (standard library) and `babel` (for extraction/compilation tooling).
    *   **Directory:** `@src/locales/{locale_code}/LC_MESSAGES/messages.po` (e.g., `@src/locales/en/LC_MESSAGES/messages.po`).
    *   **Configuration:** `.babelrc` defines extraction settings.
    *   **Workflow:**
        1.  **Mark Strings:** Use `_("Text to translate")` or `translator("Text...")` in Python code (using the `Translator` dependency from `localization.py`).
        2.  **Extract:** Run `pybabel extract -F .babelrc -o locales/messages.pot .` to create/update the template file (`messages.pot`).
        3.  **Initialize (New Language):** Run `pybabel init -i locales/messages.pot -d src/locales -l {locale_code}` (e.g., `-l es`).
        4.  **Update (Existing Language):** Run `pybabel update -i locales/messages.pot -d src/locales`.
        5.  **Translate:** Edit the `.po` files in each language directory.
        6.  **Compile:** Run `pybabel compile -d src/locales` to create binary `.mo` files used at runtime.

3.  **Localization Library (`@src/lib/localization.py`)**
    *   Initializes `gettext` using the `LOCALE_DIR`.
    *   Provides `get_translation(locale)` to load translation objects.
    *   Provides a `Translator` class dependency which gets the request's locale and offers `gettext` and `ngettext` methods.

4.  **API Response Localization**
    *   **Error Messages:** Standard error messages (e.g., for `HTTPException`) should be translated using the `Translator` dependency within exception handlers or before raising the exception.
    *   **Descriptive Text:** Any descriptive text returned in API responses (that isn't entity-specific data) should also be passed through the `Translator`.
    *   **Example:** `detail=translator("Item not found")`

5.  **Data Localization (e.g., Product Names/Descriptions)**
    *   **Strategy:** Store localized attributes in separate, related tables.
    *   **Example (`products`):**
        *   `products` table stores core, non-localizable data (SKU, price, stock, tenant_id).
        *   `product_translations` table stores `product_id` (FK), `locale` (e.g., 'en', 'es'), `name`, `description`.
    *   **Schema:** Requires adding tables like `product_translations`, `category_translations`, etc. (See relevant schema files for details if implemented).
    *   **Querying:** Service/repository layer needs to fetch data for the *correct locale* based on the resolved `request.state.request_locale`. This might involve joining the translation table or performing separate lookups.
    *   **Fallback:** If a translation for the requested locale doesn't exist, fall back to the default language (e.g., 'en') or return an indicator that the translation is missing.

6.  **Formatting (Dates, Times, Numbers, Currencies)**
    *   **Library:** Use the `babel` library for locale-aware formatting.
    *   **Integration:**
        *   **Recommendation:** Perform formatting primarily in the **frontend** application that consumes the API, using the `Content-Language` header or the locale information provided in user settings/API responses.
        *   **API:** The API should generally return data in standard, locale-neutral formats (e.g., ISO 8601 timestamps, numbers as numbers, currency amounts as integers in the smallest unit alongside the currency code).
        *   **Server-Side Formatting (If Required):** If the API *must* return pre-formatted strings, use `babel.numbers.format_currency`, `babel.dates.format_datetime`, etc., within the API endpoint, using the resolved locale from `request.state.request_locale`.
    *   **Example (Python using Babel):**
        ```python
        from babel.numbers import format_currency
        from babel.dates import format_datetime
        from datetime import datetime

        locale = get_locale_from_state(request) # e.g., 'es_ES'
        amount = 123456 # cents
        currency_code = 'USD'
        now = datetime.now()

        formatted_currency = format_currency(amount / 100.0, currency_code, locale=locale)
        formatted_datetime = format_datetime(now, format='medium', locale=locale)
        # -> formatted_currency might be '$1,234.56' or '1.234,56 US$' depending on locale
        # -> formatted_datetime might be 'Oct 27, 2023, 1:30:00 PM' or '27 oct 2023, 13:30:00'
        ```

## Summary

This strategy combines standard tools (`gettext`, `babel`) with FastAPI middleware and dependencies to provide a comprehensive approach to i18n/l10n, covering locale resolution, UI/API string translation, data localization, and formatting. 