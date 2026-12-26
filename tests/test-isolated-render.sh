#!/bin/sh
# Exercise the actual native and VM entry points in separate processes.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
sdk=$(cd "${NIL_SDK:-$root/../exec-nil-framework/sdk}" && pwd)
stdlib="$sdk/nilstd"
if [ -d "$stdlib/src" ]; then stdlib="$stdlib/src"; fi
out=$(mktemp -d "${TMPDIR:-/tmp}/nilweb-isolated.XXXXXXXX")
out=$(cd "$out" && pwd)
trap 'rm -rf "$out"' EXIT
trap 'exit 1' HUP INT TERM

compile() {
    "$sdk/nilcompiler" --quiet --sdk-path "$stdlib" -I "$root/src" "$@"
}

cd "$root"
compile --native -o "$out/render" tests/isolated-render.matrix
"$out/render"
compile --no-bundle -o "$out/render.nil" tests/isolated-render.matrix
"$sdk/nilinterpreter" --no-ai "$out/render.nil"

# The VM can also run the cached server and isolated entry points together.
compile --no-bundle -o "$out/cache.nil" tests/isolated-cache.matrix
cp -R tests/templates "$out/private-templates"
cd "$out"
"$sdk/nilinterpreter" --no-ai cache.nil
