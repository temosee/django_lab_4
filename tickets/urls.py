from django.urls import path

from . import api, views

urlpatterns = [
    path('', views.ticket_list, name='ticket_list'),
    path('tickets/new/', views.ticket_create, name='ticket_create'),
    path('tickets/<int:pk>/', views.ticket_detail, name='ticket_detail'),
    path('tickets/<int:pk>/edit/', views.ticket_edit, name='ticket_edit'),
    path('tickets/<int:pk>/status/', views.change_status, name='change_status'),
    path('tickets/<int:pk>/comment/', views.add_comment, name='add_comment'),
    path('tickets/<int:pk>/attach/', views.upload_attachment, name='upload_attachment'),
    path('tickets/<int:pk>/delete/', views.ticket_delete, name='ticket_delete'),
    path('moderator/', views.moderator_panel, name='moderator_panel'),
    path('audit/', views.audit_log, name='audit_log'),
    path('settings/', views.settings_view, name='settings'),

    path('api/tickets/', api.tickets_collection, name='api_tickets'),
    path('api/tickets/<int:pk>/', api.ticket_item, name='api_ticket'),
    path('api/tickets/<int:pk>/comments/', api.ticket_comments, name='api_ticket_comments'),
    path('api/audit/', api.audit_collection, name='api_audit'),
]
