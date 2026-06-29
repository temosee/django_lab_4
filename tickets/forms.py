from django import forms

from .models import Attachment, Comment, Profile, Ticket


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ('title', 'service', 'priority', 'description')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
        }


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('text',)
        widgets = {
            'text': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Ваш комментарий'}),
        }
        labels = {'text': ''}


class AttachmentForm(forms.ModelForm):
    class Meta:
        model = Attachment
        fields = ('file',)
        labels = {'file': ''}


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('items_per_page', 'email_notify')


class StatusForm(forms.Form):
    status = forms.ChoiceField(label='Новый статус', choices=Ticket.STATUS_CHOICES)
