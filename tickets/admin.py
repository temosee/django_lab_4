from django.contrib import admin
from django.utils.html import format_html

from .models import Attachment, AuditLog, Comment, Profile, Ticket, TicketHistory


STATUS_COLORS = {
    Ticket.NEW: ('#e1ecff', '#1f4fa3'),
    Ticket.IN_PROGRESS: ('#fff1d6', '#9a6a12'),
    Ticket.RESOLVED: ('#e1f5e6', '#1f7a3d'),
    Ticket.REJECTED: ('#f8e0e0', '#9a2a2a'),
    Ticket.CLOSED: ('#e6e8ec', '#5b6675'),
}


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'items_per_page', 'email_notify', 'created_at')
    list_filter = ('role', 'email_notify')
    search_fields = ('user__username', 'user__email')
    ordering = ('user__username',)


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    readonly_fields = ('author', 'created_at')


class AttachmentInline(admin.TabularInline):
    model = Attachment
    extra = 0
    readonly_fields = ('uploaded_by', 'uploaded_at')


class TicketHistoryInline(admin.TabularInline):
    model = TicketHistory
    extra = 0
    readonly_fields = ('changed_by', 'field', 'old_value', 'new_value', 'changed_at')
    can_delete = False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'author', 'service', 'status_badge', 'priority', 'created_at')
    list_filter = ('status', 'priority', 'service', 'created_at')
    search_fields = ('title', 'description', 'author__username')
    date_hierarchy = 'created_at'
    inlines = (CommentInline, AttachmentInline, TicketHistoryInline)
    readonly_fields = ('created_at', 'updated_at')

    @admin.display(description='Статус')
    def status_badge(self, obj):
        bg, color = STATUS_COLORS.get(obj.status, ('#e6e8ec', '#5b6675'))
        return format_html(
            '<span style="padding:2px 10px;border-radius:10px;'
            'background:{};color:{};font-weight:600;">{}</span>',
            bg, color, obj.get_status_display(),
        )


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('id', 'ticket', 'author', 'created_at')
    search_fields = ('text', 'author__username')
    ordering = ('-created_at',)


@admin.register(TicketHistory)
class TicketHistoryAdmin(admin.ModelAdmin):
    list_display = ('ticket', 'field', 'old_value', 'new_value', 'changed_by', 'changed_at')
    list_filter = ('field', 'changed_at')
    search_fields = ('ticket__title',)
    ordering = ('-changed_at',)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'method', 'path', 'status_code', 'ip', 'request_id')
    list_filter = ('method', 'status_code', 'created_at')
    search_fields = ('path', 'ip', 'user__username', 'request_id')
    date_hierarchy = 'created_at'
    readonly_fields = ('user', 'request_id', 'ip', 'user_agent', 'method', 'path', 'status_code', 'created_at')

    def has_add_permission(self, request):
        return False
