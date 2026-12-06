"""Execute automatic assignments through the installed HELLDIVERS 2 plugin."""


def execute_stratagem(plugin, key, sequence, *, guard=None):
    return plugin.upstream_runtime.execute(key, sequence, guard=guard)
