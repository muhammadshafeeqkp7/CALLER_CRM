from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Customer, clean_phone


class CustomerForm(forms.ModelForm):
    phone = forms.CharField(max_length=20)

    class Meta:
        model = Customer
        fields = ['name', 'phone', 'email', 'location', 'address', 'father_name', 'mother_name',
                  'status', 'priority', 'source', 'tags', 'owner', 'next_followup', 'notes']
        widgets = {'next_followup': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
                   'address': forms.Textarea(attrs={'rows': 2}), 'notes': forms.Textarea(attrs={'rows': 3})}

    def clean_phone(self):
        phone = clean_phone(self.cleaned_data['phone'])
        if len(phone) != 10:
            raise forms.ValidationError('Enter a 10 digit number')
        if Customer.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This number already exists')
        return phone


class RegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = ['username', 'email']


class ProfileForm(forms.Form):
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=15, required=False, help_text='Your number, used for click to call')


class LoginForm(AuthenticationForm):
    def clean(self):
        try:
            return super().clean()
        except forms.ValidationError:
            user = User.objects.filter(username=self.cleaned_data.get('username'), is_active=False).first()
            if user and user.check_password(self.cleaned_data.get('password', '')):
                raise forms.ValidationError('Your account is disabled. Contact your admin.')
            raise
