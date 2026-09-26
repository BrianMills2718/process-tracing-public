# Cloudflare static replay

This package publishes the accepted 18 Brumaire report at
<https://brianmills.dev/process-tracing/>. It is a static, source-steppable
replay of one accepted artifact—not the interactive Process Tracing runner and
not evidence that the broader validation program is complete.

The exact release bytes and their source/result/export hashes are recorded in
`provenance.json`. Before deployment, verify the asset:

```bash
sha256sum -c <(jq -r '"\(.artifact_sha256)  \(.artifact)"' provenance.json)
npm install --no-audit --no-fund
npm run check
npm run deploy
```

After deployment, download the public page and require the same byte count and
SHA-256. Cloudflare is the canonical public host; the Mac Mini is not in the
request path. Roll back by redeploying the prior known-good Worker version or
the prior committed artifact.
