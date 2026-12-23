## Establishing a connection

Sendspin has two standard ways to establish connections: server-initiated and client-initiated. Server-initiated connections are RECOMMENDED as they provide standardized multi-server behavior.

Servers MUST support both methods described below. Clients MUST use exactly one of the two methods at a time, advertising or discovering accordingly.

Connections to an address advertised via mDNS MUST use plain `ws://`. The [Noise layer](#encryption) inside the WebSocket payloads provides confidentiality and integrity on every connection, and authenticates both sides on a [paired session](README.md#definitions).

### Server-initiated connections

Clients announce their presence via mDNS using:
- Service type: `_sendspin._tcp.local.`
- Port: The port the Sendspin client is listening on (recommended: `8928`)
- TXT record: `path` key specifying the WebSocket endpoint, REQUIRED (recommended value: `/sendspin`)
- TXT record: `name` key specifying the friendly name of the client (OPTIONAL)

The server discovers available clients through mDNS and connects to each client via WebSocket using the advertised address and path. The server MUST NOT connect to an advertised loopback or unspecified address (including one in IPv4-mapped IPv6 form), or when the advertised `path` does not match the `path-absolute` rule of [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986#section-3.3). The server MUST NOT include an `Origin` header in the upgrade request. When it connects to an advertised address, the server MUST NOT follow an HTTP redirect it receives in response to the upgrade request.

The client MUST reject a WebSocket upgrade request to its Sendspin endpoint that carries an `Origin` header.

The TXT `name` SHOULD match the `name` the client sends in [`client/hello`](messaging.md#client--server-clienthello). It is only a discovery-time hint; if the two differ, the `client/hello` value is authoritative. The TXT `name` is [plain text](README.md#definitions).

Clients MUST NOT manually connect to servers while advertising `_sendspin._tcp`.

#### Multiple servers (server-initiated)

A client admits one connection at a time. It MAY admit more, as long as at most one admitted connection has `'playback'` in its [`activities`](messaging.md#server--client-serveractivate) and at most one has `'pairing'`. One connection MAY have both.

Clients MUST persistently store the `server_id` of the server that most recently held an admitted connection while `'playback'` was among its `activities` (the **last-playback server**).

When a new server connects, the client lets the handshake complete before applying admission; the new connection is provisional until its first [admissible](messaging.md#server--client-serveractivate) `server/activate` declares its activities. The client arbitrates that activation and every later one, and MUST NOT arbitrate an activation that is not [admissible](messaging.md#server--client-serveractivate).

An activation conflicts with another admitted connection when it declares an activity, `'playback'` or `'pairing'`, that the other connection already has in its `activities`. An activation on a provisional connection also conflicts with an admitted connection with the same `server_id`, and wins against it regardless of the rules below. On a client that admits only one connection at a time, an activation on a provisional connection always conflicts with the admitted connection. A client MAY cap how many connections it admits at once. When a client is at its cap and an activation on a provisional connection conflicts with no admitted connection, it conflicts with each admitted connection with empty `activities` instead, and the client rejects it if there is none. The client compares the activating connection with each connection it conflicts with, classifying each by the highest-ranked activity in its `activities`, and the activating connection by those the activation declares, from highest to lowest:

- `'playback'`
- `'pairing'`

A connection with empty `activities` ranks lowest. The activating connection wins when it ranks higher or equal, and loses when it ranks lower. Two exceptions:

- A connection with a [pairing attempt](pairing.md#entering-and-leaving-pairing) in progress is not displaced: the activating connection loses against it.
- When both connections have empty `activities`, the activating connection wins only if its `server_id` matches the last-playback server (and the other's does not).

The client applies an activation that conflicts with no connection or wins against every connection it conflicts with, admitting its connection if provisional, and displaces those connections. Otherwise it rejects the activating connection.

A provisional connection that has not sent an admissible `server/activate` within 30 seconds is dropped. Clients MAY cap how many provisional connections they hold at once, rejecting further incoming connections as if they were lower priority, or closing them without [`client/goodbye`](messaging.md#client--server-clientgoodbye) before the initial Noise handshake completes.

A displaced connection receives [`client/goodbye`](messaging.md#client--server-clientgoodbye) reason `'another_server'`. A rejected connection, provisional or admitted, receives [`client/goodbye`](messaging.md#client--server-clientgoodbye) reason `'concurrent_attempt'` (or [`pair/abort`](pairing.md#client--server-pairabort) reason `'concurrent_attempt'` if the rejected activation declares `'pairing'`). The client then closes the connection.

A server that already holds a connection to a client MUST NOT open another connection to it for pairing. It pairs on the existing connection instead.

### Client-initiated connections

If clients prefer to initiate the connection instead of waiting for the server to connect, the server MUST be discoverable via mDNS using:
- Service type: `_sendspin-server._tcp.local.`
- Port: The port the Sendspin server is listening on (recommended: `8927`)
- TXT record: `path` key specifying the WebSocket endpoint, REQUIRED (recommended value: `/sendspin`)
- TXT record: `name` key specifying the friendly name of the server (OPTIONAL)

Clients SHOULD discover the server through mDNS. A client that discovers the server initiates a WebSocket connection using the advertised address and path. The client MUST NOT connect to an advertised loopback or unspecified address (including one in IPv4-mapped IPv6 form), or when the advertised `path` does not match the `path-absolute` rule of [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986#section-3.3). When it connects to an advertised address, the client MUST NOT follow an HTTP redirect it receives in response to the upgrade request.

The TXT `name` SHOULD match the `name` the server sends in [`server/hello`](messaging.md#server--client-serverhello). It is only a discovery-time hint; if the two differ, the `server/hello` value is authoritative. The TXT `name` is [plain text](README.md#definitions).

Clients MUST NOT advertise `_sendspin._tcp` while using client-initiated connections.

#### Multiple servers (client-initiated)

Unlike server-initiated connections, servers cannot reclaim clients by reconnecting. How clients handle multiple discovered servers, server selection, and switching is implementation-defined.

**Note:** After this point, Sendspin works independently of how the connection was established.

## Encryption

All Sendspin connections are encrypted with the [Noise Protocol Framework](https://noiseprotocol.org/noise.html). A [paired session](README.md#definitions) also authenticates both sides, and the [Sentinel PSK](#pre-shared-key) provides no authentication on its own.

### Pattern

Sendspin uses the `KKpsk2` Noise pattern with ML-KEM-1024 ([FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)) key encapsulation added, see [Handshake](#handshake). All static keys are known to both parties before the handshake, because [`client/init`](messaging.md#client--server-clientinit) and [`server/init`](messaging.md#server--client-serverinit) carry them in `keys`. A [pre-shared key](#pre-shared-key) is mixed in at the end of the handshake's second message.

The **server is the Noise initiator**, the **client is the Noise responder**, regardless of which side initiated the WebSocket connection.

**Security properties:** The confidentiality and authentication of a [paired session](README.md#definitions) rest on its [long-term PSK](README.md#definitions): they hold against an attacker who can break X448 and ML-KEM-1024 but does not hold the PSK. The following hold unless the attacker breaks both X448 and ML-KEM-1024:

- The confidentiality of the first handshake message's payload, which is encrypted before the PSK is mixed in.
- Forward secrecy, provided by the ephemeral keys in each handshake: compromise of static keys or the PSK does not retroactively decrypt prior sessions' transport traffic (the exception is the first handshake message's payload, recoverable with the client's static keys).
- Against a passive attacker, the confidentiality of a session keyed by the [Sentinel PSK](#pre-shared-key), whose value is public.
- On a session keyed by the Sentinel PSK, the proof that a peer holds the static keys of its `client_id` or `server_id`. The [operator approval](pairing.md#unpaired-access) of a client and the [credential-mismatch signal](#sentinel-fallback) rely on it.
- The secrecy of a [pairing code](README.md#definitions) used in code-based [pairing](pairing.md#wrapping), and of the long-term PSK that pairing delivers. An attacker who recorded a pairing attempt recovers the pairing code, and any PSK it delivered, with one break of X448 and one of ML-KEM-1024 per guess. The exception is the `'qr_code'` [emission format](pairing.md#dynamic-pairing-code-flow), whose 24-byte pairing code is beyond guessing. A recovered static pairing code stays valid for later pairings.
- Against another holder of the [pairing token](pairing.md#pairing-token), the client's authentication to the server and the secrecy of the long-term PSK delivered in the [pairing PSK flow](pairing.md#pairing-psk-flow).

Replay protection is provided by Noise's per-direction transport counter; a repeated or out-of-order ciphertext fails AEAD decryption and aborts the connection.

### Ciphers

The cipher is the `<cipher>` part of the Noise protocol name of the [handshake](#handshake). Sendspin defines two:

- `'ChaChaPoly'` - software-friendly cipher
- `'AESGCM'` - hardware-accelerated cipher (AES-NI / ARMv8 Crypto Extensions)

Servers MUST support both ciphers. Clients MUST support at least one.

The client picks one cipher and announces it in [`client/init`](messaging.md#client--server-clientinit); since servers are required to support every cipher, no negotiation is needed.

### Handshake

The handshake runs `KKpsk2` over X448 and adds ML-KEM-1024 tokens, named as in [Post Quantum Noise](https://doi.org/10.1145/3548606.3560577): `skem` encapsulates to the receiver's static key and `ekem` to its ephemeral key. Each side's `s` covers its X448 and its ML-KEM-1024 static key. The server's `e` covers an X448 and an ML-KEM-1024 ephemeral key, the client's `e` an X448 ephemeral key only:

```
-> s
<- s
...
-> skem, e, es, ss
<- ekem, skem, e, ee, se, psk
```

The Noise protocol name is `Noise_KKhybrid+psk2_448+MLKEM1024_<cipher>_SHA512`, where `<cipher>` is the connection's [cipher](#ciphers). After the [prologue](#prologue), both sides call `MixHash` on the four static public keys in this order: the server's X448 key, the server's ML-KEM-1024 key, the client's X448 key, the client's ML-KEM-1024 key.

The sender processes the tokens as follows, using the functions of the Noise specification. The receiver mirrors each step, decapsulating where the sender encapsulates. The DH tokens `es`, `ss`, `ee` and `se` call `MixKey` on the X448 output, as in `KKpsk2`.

Noise message 1 (server → client):

1. `skem` - encapsulate to the client's static ML-KEM-1024 key. Write `EncryptAndHash(ciphertext)`, which is the bare 1568-byte ciphertext because no key is set yet, then call `MixKeyAndHash(shared secret)`.
2. `e` - generate both ephemeral keypairs. Write the X448 public key (56 bytes) and call `MixHash` and then `MixKey` on it. Write the ML-KEM-1024 public key (1568 bytes) and call `MixHash` and then `MixKey` on it.
3. `es`, `ss`.
4. Write `EncryptAndHash(payload)`.

Noise message 2 (client → server):

1. `ekem` - encapsulate to the server's ephemeral ML-KEM-1024 key. Write the ciphertext (1568 bytes), call `MixHash` on it, then call `MixKey(shared secret)`.
2. `skem` - encapsulate to the server's static ML-KEM-1024 key. Write `EncryptAndHash(ciphertext)` (1584 bytes), then call `MixKeyAndHash(shared secret)`.
3. `e` - generate an X448 ephemeral keypair. Write the public key (56 bytes) and call `MixHash` and then `MixKey` on it.
4. `ee`, `se`.
5. `psk` - call `MixKeyAndHash(PSK)`.
6. Write `EncryptAndHash(payload)`.

Noise message 1 is 3208 bytes plus its payload, and Noise message 2 is 3226 bytes.

Each side MUST apply the encapsulation key check of FIPS 203, Section 7.2, to every ML-KEM-1024 public key it receives. A `client/init` whose `keys.mlkem1024` fails the check is `'malformed'`; any other failed check is a [silent failure](#failure-handling).

**Note:** This is the `hybridKKpsk2` pattern of the [Clatter](https://github.com/jmlepisto/clatter) library, except for the protocol name and that the client's `e` sends no ML-KEM-1024 key.

### Identities

The `client_id` and `server_id` are the routing/persistence identifiers of the client and server. Each is derived from the static public keys that side uses in the Noise handshake, an X448 key and an ML-KEM-1024 key. They are not sent: [`client/init`](messaging.md#client--server-clientinit) and [`server/init`](messaging.md#server--client-serverinit) carry the public keys in `keys`, and each side derives its own identifier from its public keys and the other side's from the `keys` it received:

```
client_id = base64url(SHA-512("sendspin-id-v2" || client's x448 public key || client's mlkem1024 public key)[0..31])
server_id = base64url(SHA-512("sendspin-id-v2" || server's x448 public key || server's mlkem1024 public key)[0..31])
```

The hash input is the UTF-8 bytes of the literal label `"sendspin-id-v2"` (no separator, no NUL terminator) followed by the raw 56-byte X448 public key and the raw 1568-byte ML-KEM-1024 public key; `[0..31]` takes the first 32 bytes of the output. Each identifier is 43 characters (no padding).

The reference vector for `x448 = 0x00 0x01 … 0x37` and for `mlkem1024` the 1568 bytes whose byte at index `i` is `i mod 256`:

```
client_id = 0x7c51d721c90587f6407463553a771bbfc32302f7a5ec0c0bedffddc6725d2a65
          = base64url "fFHXIckFh_ZAdGNVOncbv8MjAvel7AwL7f_dxnJdKmU"
```

The private keys MUST be drawn from a [CSPRNG](README.md#definitions) per device and MUST NOT be a fixed default shared across devices.

**Key rotation:** Each side's static keypairs are intended to be long-lived; the identifiers are derived from the public keys, so rotating a keypair changes the identity. A server that rotates a static keypair (e.g., reprovisioned hardware, migrated host, lost private key) appears to clients as a different server. Operators who want to preserve identity across server moves must preserve the server's static private keys (e.g., as part of the server's backup/restore set).

### Pre-shared key

The PSK is mixed into the handshake state at the end of the second handshake message (the `psk2` modifier). The transport-mode keys derived after the handshake therefore include the PSK, but the first handshake message's payload (sent by the server) is encrypted without the PSK mixed in.

To let the client select the right PSK before the PSK must be mixed in, the server includes a `psk_id` and a `psk_category` in the first handshake message's payload. The identifier is a 43-character base64url-encoded value (no padding) of the first 32 bytes of a SHA-512 output, derived deterministically from the PSK:

```
psk_id = base64url(SHA-512("sendspin-psk-id-v1" || PSK)[0..31])
```

The label is the UTF-8 byte sequence of the literal characters shown (no NUL terminator, no surrounding quotes); `||` denotes byte concatenation and `[0..31]` the first 32 bytes. The same formula applies to all three PSK categories (long-term, pairing, Sentinel); the client stores each of its PSKs tagged with its category. `psk_category` declares which category the server is using the referenced PSK as - `'lt'` (long-term), `'pr'` (pairing), or `'sn'` (Sentinel) - so a match binds both sides to the same category, which determines how to proceed. The handshake is the same in all three cases; only the PSK input differs.

The **Sentinel PSK** is a published constant used as the PSK input whenever no other PSK applies. It provides no authentication on its own (its value is public); authentication, when needed, is established later during [Pairing](pairing.md#pairing). The Sentinel value is:

```
Sentinel PSK = SHA-512("sendspin-sentinel-psk-v1")[0..31]
             = 0x3b1b81aee69a2764a065136aa50042004f8a7b2a8f9ae95b9ada32ebbd285e61
```

and its `psk_id` is therefore also a published constant:

```
Sentinel psk_id = 0xfa0f7dc1273c6d2944a29cf112e65fd4ad7420d3a658e9fd0e1fb39d5467c9a9
                = base64url "-g99wSc8bSlEopzxEuZf1K10INOmWOn9Dh-znVRnyak"
```

The client decrypts the first handshake message's payload (possible without a PSK, as noted above), compares the included `psk_id` to the hash of each candidate PSK of the declared `psk_category`, and selects the one that matches. It then mixes that PSK in to process the second handshake message. If no candidate matches, the client falls back to the Sentinel PSK (see [Sentinel fallback](#sentinel-fallback)).

Each [long-term PSK](README.md#definitions) is persisted in a [pairing record](pairing.md#pairing-records) alongside the server's `server_id`. After a `psk_id` match, the client verifies that the matched PSK's stored `server_id` equals the one derived from [`server/init`](messaging.md#server--client-serverinit); mismatch fails the handshake.

### Sentinel fallback

A `psk_id` lookup miss means the server referenced a credential the client cannot use: the client lost its pairing record (e.g., a [factory reset](README.md#definitions), [eviction](pairing.md#pairing-records), or storage failure), an interrupted [pairing finalize](pairing.md#server--client-serverpair-finalize) left the client without the record the server persisted, or the client holds the referenced PSK under a different category than the declared `psk_category`. On a lookup miss in the initial handshake the client completes the second handshake message with the Sentinel PSK instead of failing. The fallback applies only there: a miss during a [re-handshake](#re-handshake), and a failed stored-`server_id` post-match check (a misbinding, not a miss), fail the handshake as before.

The server verifies the second handshake message against the PSK its first message referenced. If that fails and the referenced PSK was not the Sentinel, it verifies the same message against the Sentinel PSK before treating the handshake as failed. A second message that validates under the Sentinel is an authenticated **credential-mismatch signal**: the handshake authenticates the client's static key, so the signal proves its holder could not use the referenced PSK. The signal alone MUST NOT cause either side to remove or replace a record.

The session proceeds as an ordinary [unpaired](README.md#definitions) Sentinel-keyed one, except that the server MUST NOT activate roles or declare the `'playback'` activity while its pairing record exists - the session carries a [pairing](pairing.md#pairing) exchange or stays idle. The server SHOULD surface the mismatch to its operator and offer re-pairing, which replaces the record and restores normal service.

### Prologue

The prologue mixed into the Noise handshake state on both sides is the concatenation of the exact bytes of [`client/init`](messaging.md#client--server-clientinit) followed by the exact bytes of [`server/init`](messaging.md#server--client-serverinit), as transmitted on the wire (the JSON-encoded UTF-8 message body, without the WebSocket framing). This binds the cleartext init exchange to the handshake; tampering causes the handshake to fail.

Both sides MUST hash the raw message bytes exactly as sent and received, not a re-encoding of the parsed message.

### Failure handling

A server-side failure decided from the cleartext [`client/init`](messaging.md#client--server-clientinit) alone - a `versions` with no supported entry, an unknown `cipher`, or a message that is not valid JSON of the defined shape - is an **init failure**: the server MUST send [`server/error`](messaging.md#server--client-servererror) with the matching reason, then close the connection. The message is unauthenticated, so even a recognized reason is only a hint for logging and operator display, and the client treats an unrecognized one as [plain text](README.md#definitions).

A `client/init` that parses as JSON of the message envelope and whose `versions` is a non-empty array of integers, none of which the server implements, is `'unsupported_version'` regardless of its other payload fields, since a future version may define a different shape. Every other shape failure, including input that is not valid JSON, is `'malformed'`; `cipher` is checked after `versions`, then the remaining fields. A server that closes the connection on a `client/init` beyond a [size or nesting limit](messaging.md#communication), or on one with a [repeated key](messaging.md#communication), does so as an init failure with reason `'malformed'`.

Every other handshake-phase failure - a client-side rejection of `server/init`, a handshake timeout, a malformed inner `noise/handshake` payload, any cleartext handshake message other than `client/init` beyond a size or nesting limit or with a repeated key, a `psk_id` lookup miss without the [Sentinel fallback](#sentinel-fallback), Noise AEAD failure, AEAD failure once in transport mode, or a cleartext message received after switching to transport mode - is a **silent failure**: the detecting side closes the connection without sending any further message.

Implementations SHOULD apply a timeout (e.g., 30 seconds) for each side to receive the next expected message during the prologue and Noise-handshake phases.

### Re-handshake

The server MAY rerun the Noise handshake in transport mode to swap session keys without closing the WebSocket - typically to promote the session to paired after a successful [pairing](pairing.md#pairing) or to switch from Sentinel to a pairing PSK. The server SHOULD re-handshake to rotate session keys on long-running connections.

The server initiates, as in the original handshake. The two [`noise/handshake`](messaging.md#client--server-noisehandshake) messages are sent as encrypted binary messages inside the current channel; `psk_id` and `psk_category` in noise message 1 select the PSK for the new session. `client/init` and `server/init` are not re-sent - the core version, the static keys, `client_id`, `server_id`, and `cipher` carry over. The new handshake's prologue is the prior handshake's hash `h`. Once the new keys are in place, the server MUST send [`server/activate`](messaging.md#server--client-serveractivate) as its first message under the new keys. Neither [`server/hello`](messaging.md#server--client-serverhello) nor [`client/hello`](messaging.md#client--server-clienthello) is re-sent. That activation is a subsequent one on the same connection. The activation rules, including those for omitted `active_roles`, apply under the newly matched PSK.

The server MUST NOT start new application messages after sending Noise message 1, nor the client after receiving it, except for the handshake, `server/activate`, and [`client/goodbye`](messaging.md#client--server-clientgoodbye). This restriction ends when the server sends, or the client receives, the new `server/activate`.

The server MUST tolerate valid old-key application messages received before Noise message 2, since the client may have sent them before receiving message 1. It MUST handle them as if the re-handshake had not started, with three exceptions for those received after it sent Noise message 1:

- Anything it sends as a result waits until after the new `server/activate`.
- It MUST discard [pairing messages](pairing.md#messages) without processing or responding.
- It MAY discard [`client/time`](messaging.md#client--server-clienttime) in the same way.

Connection state, such as open streams with their buffered data or the [time filter](messaging.md#clock-synchronization), persists across a re-handshake; only the session keys and what the handshake itself derives change.

### Version 1 connections

Core version `1` is defined by the [1.0.0 release](https://github.com/Sendspin/spec/tree/1.0.0) of this specification. A connection whose [`version`](messaging.md#server--client-serverinit) is `1` follows that release. Of this document, only the rules that name version 1 connections apply to it.

Clients and servers MUST implement version 2. A server SHOULD also implement version 1, and a client MAY. The client lists `2` in the `versions` of every [`client/init`](messaging.md#client--server-clientinit), and MUST NOT leave it out after a failed connection or a [`server/error`](messaging.md#server--client-servererror).

The **X448 identifier** of a client or server is its `client_id` or `server_id` on a version 1 connection. It is derived from its X448 public key alone:

```
X448 identifier = base64url(SHA-512("sendspin-id-v1" || x448 public key)[0..31])
```

The reference vector for `x448 = 0x00 0x01 … 0x37`:

```
X448 identifier = 0x08b4ccf016838769a2d738a12ffddb8d816ecb396e67614e7253f03298311a86
                = base64url "CLTM8BaDh2mi1zihL_3bjYFuyzluZ2FOclPwMpgxGoY"
```

**Identifier migration:** A client or server that implemented version 1 before version 2 MUST keep its X448 keypair. What the other side stored under its X448 identifier, such as a [pairing record](pairing.md#pairing-records), an [operator approval](pairing.md#unpaired-access) or the [last-playback server](#multiple-servers-server-initiated), then moves to the `client_id` or `server_id` it has on version 2 connections. The move applies only to a side that implements version 1 or once did:

- In the handshake of a version 2 connection, a side that finds nothing stored under the other side's `client_id` or `server_id` looks under the other side's X448 identifier instead. A matched PSK's stored `server_id` that equals the server's X448 identifier passes the client's [post-match check](#pre-shared-key).
- When the handshake completes, the side MUST move what it found under the X448 identifier to that `client_id` or `server_id`, leaving nothing behind. If a pairing record is among it, the side MUST NOT move anything unless the handshake completed under that record's long-term PSK.
- A [pairing](pairing.md#pairing) that completes on the connection replaces a pairing record that the side found under the X448 identifier. The side then MUST move the rest in the same way.

The handshake completes for the server when Noise message 2 validates, and for the client when it receives [`server/hello`](messaging.md#server--client-serverhello).

**Pairing tokens:** A [pairing token](pairing.md#pairing-token) whose `id_version` is `1` carries the client's X448 identifier as its `client_id`. A token fixed before the client implemented version 2 is one, and a client that implements version 1 MAY expose one next to its token with `id_version` `2`. On a version 2 connection, the server treats the decoded `client_id` of such a token as matching the connection's `client_id` when it matches the client's X448 identifier.

**Pairing without ML-KEM-1024:** A server MUST NOT send the pairing [`server/activate`](messaging.md#server--client-serveractivate) unless its operator has confirmed the pairing, when either of these holds:

- The connection is a version 1 connection.
- The pairing token's `id_version` is `1`.

Before the operator confirms, the server MUST tell the operator that the pairing lacks the protection of ML-KEM-1024. When the pairing token's `id_version` is `1` on a version 2 connection, it MUST also tell the operator to enter the client's token whose `id_version` is `2` instead, if the client has one.

**Security properties:** On a version 2 connection the following rest on X448 alone:

- Against another holder of a [pairing token](pairing.md#pairing-token) whose `id_version` is `1`, the client's authentication to the server.
- The move of what a side stores under the other side's X448 identifier, when no pairing record is among it, in an identifier migration.
- Against a party able to complete a pairing, the replacement of a pairing record that a side stores under the other side's X448 identifier.
- The secrecy of a [static pairing code](pairing.md#static-pairing-code-flow) that was used in a pairing attempt on a version 1 connection.
