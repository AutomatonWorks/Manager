<script lang="ts">
  import ClientList from './components/ClientList.svelte';
</script>

<header>
  <h1>Automaton Manager</h1>
  <span class="version">v{__APP_VERSION__}</span>
</header>

<main>
  <ClientList />
</main>

<style>
  header {
    display: flex;
    align-items: baseline;
    gap: 0.75rem;
    padding: 0.75rem 16px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
  }

  h1 {
    margin: 0;
    font-size: 1.1rem;
  }

  .version {
    color: var(--muted);
    font-size: 0.85rem;
  }

  main {
    max-width: 960px;
    margin: 0 auto;
    padding: 1rem 16px;
  }
</style>
