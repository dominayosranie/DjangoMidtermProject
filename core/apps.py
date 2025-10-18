from django.apps import AppConfig
import os
from django.db.models.signals import post_migrate
from django.conf import settings


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        # Create/update Facebook SocialApp from environment on migrate
        from allauth.socialaccount.models import SocialApp

        def ensure_facebook_app(sender, **kwargs):
            # Support multiple common env var names
            app_id = (
                os.getenv('FACEBOOK_APP_ID')
                or os.getenv('OAUTH_FACEBOOK_CLIENT_ID')
                or os.getenv('SOCIAL_FACEBOOK_CLIENT_ID')
            )
            secret = (
                os.getenv('FACEBOOK_APP_SECRET')
                or os.getenv('OAUTH_FACEBOOK_CLIENT_SECRET')
                or os.getenv('SOCIAL_FACEBOOK_CLIENT_SECRET')
            )
            if not app_id or not secret:
                return
            site_id = getattr(settings, 'SITE_ID', 1)
            social_app, _ = SocialApp.objects.get_or_create(
                provider='facebook',
                name='Facebook',
                defaults={'client_id': app_id, 'secret': secret},
            )
            # Update credentials if changed
            changed = False
            if social_app.client_id != app_id:
                social_app.client_id = app_id
                changed = True
            if social_app.secret != secret:
                social_app.secret = secret
                changed = True
            if changed:
                social_app.save()
            # Attach site
            try:
                from django.contrib.sites.models import Site
                site = Site.objects.get(id=site_id)
                if site not in social_app.sites.all():
                    social_app.sites.add(site)
            except Exception:
                pass

        post_migrate.connect(ensure_facebook_app, sender=self)
