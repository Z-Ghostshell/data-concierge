# Security

Report a vulnerability by opening a private GitHub security advisory on this repository. Please do not file a public issue for a secret leak or an authentication bypass.

This snapshot does not include production credentials. If you run it yourself, keep API keys in `.env` (gitignored) or in a node-environment profile, and do not commit them.

The private source tree this snapshot is cut from has contained live third-party API keys in a local env file. Those keys are not in this repository. Anyone who has cloned the private tree should rotate the search, labor-statistics, economic-statistics, census, and events API keys that were stored there.
