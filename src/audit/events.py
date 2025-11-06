from enum import Enum

class AuditEventType(str, Enum):
    """Defines the types of events captured in the audit log."""

    # --- Authentication & Session --- 
    USER_LOGIN_SUCCESS = "user.login.success"
    USER_LOGIN_FAILURE = "user.login.failure"
    USER_LOGOUT = "user.logout"
    PASSWORD_CHANGE_SUCCESS = "user.password.change.success"
    PASSWORD_RESET_REQUEST = "user.password.reset.request"
    PASSWORD_RESET_SUCCESS = "user.password.reset.success"
    TOKEN_REFRESH = "user.token.refresh"
    # MFA_SETUP = "user.mfa.setup"
    # MFA_VERIFY_SUCCESS = "user.mfa.verify.success"
    # MFA_VERIFY_FAILURE = "user.mfa.verify.failure"

    # --- API Keys --- 
    API_KEY_CREATE = "apikey.create"
    API_KEY_DELETE = "apikey.delete"
    API_KEY_UPDATE = "apikey.update" # e.g., changing description/scopes
    API_KEY_VALIDATION_SUCCESS = "apikey.validation.success" # Optional: High volume?
    API_KEY_VALIDATION_FAILURE = "apikey.validation.failure"

    # --- Resource CRUD (Examples - Add specifics per resource) ---
    # Products
    PRODUCT_CREATE = "product.create"
    PRODUCT_UPDATE = "product.update"
    PRODUCT_DELETE = "product.delete"
    # Categories
    CATEGORY_CREATE = "category.create"
    CATEGORY_UPDATE = "category.update"
    CATEGORY_DELETE = "category.delete"
    # Orders (Example)
    ORDER_CREATE = "order.create"
    ORDER_UPDATE_STATUS = "order.update.status"
    ORDER_DELETE = "order.delete"
    # Users (Admin actions)
    USER_CREATE = "admin.user.create"
    USER_UPDATE = "admin.user.update" # e.g., role change, status change
    USER_DELETE = "admin.user.delete"
    
    # --- Authorization & Permissions --- 
    ROLE_CREATE = "authz.role.create"
    ROLE_UPDATE = "authz.role.update"
    ROLE_DELETE = "authz.role.delete"
    PERMISSION_ASSIGN = "authz.permission.assign" # To role or user
    PERMISSION_REVOKE = "authz.permission.revoke"
    USER_ROLE_ASSIGN = "authz.user_role.assign"
    USER_ROLE_REVOKE = "authz.user_role.revoke"

    # --- Tenant Management --- 
    TENANT_CREATE = "tenant.create"
    TENANT_UPDATE = "tenant.update" # e.g., name, settings
    TENANT_DELETE = "tenant.delete"
    TENANT_SETTING_CHANGE = "tenant.setting.change" # e.g., changing payment config
    USER_INVITE = "tenant.user.invite"
    USER_JOIN = "tenant.user.join"
    USER_REMOVE = "tenant.user.remove" # From tenant

    # --- Configuration Changes ---
    # Example: Changes made via an admin interface
    SYSTEM_CONFIG_CHANGE = "system.config.change"

    # --- Data Operations ---
    DATA_EXPORT = "data.export"
    DATA_IMPORT = "data.import"

    # --- Webhooks ---
    WEBHOOK_CREATE = "webhook.create"
    WEBHOOK_UPDATE = "webhook.update"
    WEBHOOK_DELETE = "webhook.delete"
    WEBHOOK_TEST_SENT = "webhook.test.sent"

    # --- Security Events ---
    SUSPICIOUS_ACTIVITY_DETECTED = "security.suspicious_activity"
    RATE_LIMIT_EXCEEDED = "security.rate_limit.exceeded"
    CSRF_FAILURE = "security.csrf.failure" # If applicable

    # --- Other --- 
    GENERIC_OPERATION = "generic.operation" # Fallback 