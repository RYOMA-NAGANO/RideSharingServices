from django import forms


class SignUpForm(forms.Form):
    email = forms.EmailField(label="Email", required=True)
    name = forms.CharField(label="Name", max_length=150, required=True)
    password = forms.CharField(label="Password", widget=forms.PasswordInput, required=True)
    is_driver = forms.BooleanField(label="Register as driver", required=False)


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email", required=True)
    password = forms.CharField(label="Password", widget=forms.PasswordInput, required=True)
