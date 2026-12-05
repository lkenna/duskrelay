# Optional multiplayer foundation

This package is intentionally separate from the game. It defines a versioned order envelope and bounded length-prefixed JSON transport over an already-connected stream. It opens no ports. Its socket-pair tests run entirely on the local machine.

A future host can assign a side to each peer, compare an incoming revision with its authoritative match revision, translate an intent into a legal game order, then publish updated state. Connection setup, authentication, reconnection, and client UI are future work.
