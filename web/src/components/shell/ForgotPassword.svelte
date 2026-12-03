<script lang="ts">
  /* The forgotten-password way back in, said the same on the login screen and in Settings > Access. */
</script>

There is no reset from the dashboard. On the server, run <code>automaton-manager reset-password</code> (in the Docker
image: <code>podman exec &lt;container&gt; automaton-manager reset-password</code>), then reload this page and set a
new one. For security, that also deletes every saved HoYoLAB account.
