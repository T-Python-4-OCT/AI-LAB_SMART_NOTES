import errno
import socket
import webbrowser

from django.contrib.staticfiles.management.commands.runserver import Command as RunServer


class Command(RunServer):
    help = "Start the local notebook and open the bound address in the browser."

    def handle(self, *args, **options):
        if not options["addrport"]:
            port = 58590
            with socket.socket() as probe:
                try:
                    probe.bind(("127.0.0.1", port))
                except OSError as exc:
                    if exc.errno not in (errno.EADDRINUSE, errno.EACCES):
                        raise
                    self.stdout.write(f"Port {port} unavailable. Selecting a free port.")
                    port = 0
            options["addrport"] = f"127.0.0.1:{port}"
        options["use_reloader"] = False
        super().handle(*args, **options)

    def on_bind(self, server_port):
        super().on_bind(server_port)
        url = f"http://127.0.0.1:{server_port}/"
        self.stdout.write(f"Smart Notes: {url}  (Keep this window open.)")
        try:
            webbrowser.open_new_tab(url)
        except (OSError, webbrowser.Error):
            self.stderr.write(f"Open {url} in your browser.")
