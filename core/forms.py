from django import forms


class ContactForm(forms.Form):
    name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "sm-input"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "sm-input"}))
    message = forms.CharField(max_length=3000, widget=forms.Textarea(attrs={"class": "sm-input min-h-[120px]", "rows": 5}))
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))  # honeypot

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("Spam detected.")
        return ""
