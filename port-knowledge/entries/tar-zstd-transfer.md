# Transferring game data over SSH with tar and Zstandard

On 2026-12-12, Bō took 3.9 GiB on the RG43H's card. Uncompressed tar advanced slowly over Wi-Fi. The second attempt streamed tar in Zstandard level 1 and extracted on the other side with `tar --zstd -xf -`. It transferred the whole tree without writing a compressed file on the PC or on the card.

The script used is in `<ports>/bo-teal-lotus/scripts/install-rg43h.py`. It uses OpenSSH with a known host key, Python 3.14+ (`compression.zstd`), tar on Windows and tar with Zstandard on the console. The data goes to a staging folder on the same card. The script verifies the SHA-256 of the ZIP and of FMOD and publishes the launcher last, after extracting the game. Adapt the port's paths and confirm the free space before applying it to another game. Poorly compressible content may gain less.
