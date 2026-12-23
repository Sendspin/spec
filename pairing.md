## Pairing

Pairing is the one-time setup that mutually authenticates a client and a server. The pairing flow uses the same WebSocket endpoint and [Noise handshake](connection.md#encryption) as every other connection; only the PSK fed into the handshake and the client's post-handshake routing differ (see [Pre-shared key](connection.md#pre-shared-key)). After any successful pairing both sides persist the new pairing record, then the server initiates an in-band [re-handshake](connection.md#re-handshake) to the newly delivered `long_term_psk`, promoting the channel to a paired session without closing the WebSocket.

This specification defines three pairing methods. Servers MUST implement all three; clients MUST implement the pairing PSK method and MAY implement additionally other methods.

### Methods

1. **Pairing PSK** - pairing authenticated by a [pairing PSK](README.md#definitions); no PAKE round, no pairing code. See [Pairing PSK flow](#pairing-psk-flow).
2. **Dynamic pairing code** - pairing with a per-session [pairing code](README.md#definitions) that the client derives from a commit-and-reveal binding to the Noise handshake and emits via an out-channel (display, speaker, etc.) for the operator to enter into the server. See [Dynamic pairing code flow](#dynamic-pairing-code-flow).
3. **Static pairing code** - pairing with a fixed [pairing code](README.md#definitions). Appropriate for devices with no out-channel; vulnerable to MITM if the pairing code is disclosed. See [Static pairing code flow](#static-pairing-code-flow).

A code-based pairing runs over a Sentinel-keyed connection: the channel is unauthenticated until a [PAKE](#pake) round completes. The round establishes trust from scratch and produces a new [long-term PSK](README.md#definitions).

The client reveals the new long-term PSK only after `server_kc` verifies, and only as `wrapped_psk` [sealed under the PAKE key](#wrapping): a peer that cannot complete the PAKE - wrong pairing code, or a man in the middle relaying between two handshakes, whose differing `h` gives each leg a different `sid` - neither triggers the reveal nor can unwrap it.

Static pairing methods (pairing PSK, static pairing code) do not use the device's out-channel. Dynamic pairing (dynamic pairing code) takes over the out-channel - typically the audio output or display - to emit the per-session pairing code.

Clients with a usable out-channel (display, speaker, etc.) SHOULD offer `dynamic_pairing_code` rather than `static_pairing_code`, which is intended for devices without one. Clients with an out-channel able to render a QR code should also offer the `'qr_code'` [emission format](#dynamic-pairing-code-flow).

### Pairing records

Each successful pairing produces a pairing record: the new [long-term PSK](README.md#definitions) persisted together with the server's `server_id`. The client MUST persist the new record, replacing any record it already holds for the server.

The server persists the long-term PSK together with the client's `client_id`.

A client MUST be able to store at least 5 pairing records; more is allowed. When a pairing completes at capacity, the client MUST evict an existing record so that the new record persists - a pairing never fails for lack of record storage. Which record is evicted is implementation-defined (for example, the least recently used), except that the client MUST NOT evict a record backing a currently-open connection, provisional or admitted; the client MUST cap its concurrently open paired connections below its record capacity (see [Multiple servers](connection.md#multiple-servers-server-initiated)) so an evictable record always exists.

Eviction needs no wire signal. An evicted server's next handshake references a `psk_id` the client no longer holds and lands in the [Sentinel fallback](connection.md#sentinel-fallback): the server receives an authenticated credential-mismatch signal and can offer its operator re-pairing.

### Entering and leaving pairing

Pairing can run alongside playback. A [`server/activate`](messaging.md#server--client-serveractivate) that adds `'pairing'` to `activities` does not by itself affect `active_roles`, streams, or group membership. Where a [pairing window](#pairing-window) holds server-driven output - the speaker playing the stream, the display showing artwork - the client suspends it locally, staying [`available`](messaging.md#client--server-clientstate) throughout. Streams stay open and their timeline is unaffected: a player discards the audio scheduled during the hold and afterwards resumes in sync.

Each pairing `server/activate` admits one **pairing attempt**, in progress from [`client/pair-init`](#client--server-clientpair-init) until success or [`pair/abort`](#client--server-pairabort). [`client/pair-pending`](#client--server-clientpair-pending) precedes an attempt and does not start it. The client bounds each attempt with an **attempt timeout** measured from its first message (recommended 2 minutes); on expiry it sends `pair/abort` with reason `'attempt_timeout'`.

The `server/activate` that ends the pairing transition declares the connection's resulting `activities` and `active_roles`.

The same `server/activate` can also end a pairing attempt without finalizing: sent in place of [`server/pair-finalize`](#server--client-serverpair-finalize), it persists nothing and discards any received PSK. A client that, after sending [`client/pair-finalize`](#client--server-clientpair-finalize), receives `server/activate` likewise persists nothing.

After sending `pair/abort` or another pairing `server/activate`, or leaving pairing, a server silently discards pairing messages still in flight from the client - messages sent before the client observed the abort or the `server/activate`. A client that has aborted an attempt likewise silently discards pairing messages received before the next `server/activate`. A server also silently discards pairing messages received during a [re-handshake](connection.md#re-handshake).

A server MAY send such a cancelling `server/activate` at any point during a pairing attempt. On receipt the client abandons the attempt, discarding all pairing state, and proceeds under the declared activities. A server cancelling on operator action SHOULD first send [`pair/abort`](#client--server-pairabort) with reason `'user_cancelled'`, so the client can surface why the attempt ended. Servers SHOULD apply their own timeout while waiting for [`client/pair-init`](#client--server-clientpair-init), cancelling as above on expiry.

### Unpaired access

A client MAY admit a server with no pairing record to activate roles or declare the `'playback'` activity. The session is [unpaired](README.md#definitions). Whether a client admits unpaired access is governed by its `unpaired_access` setting: the default is the manufacturer's choice, changing it is a local client action (manufacturer-defined), and the current value is advertised in [`client/hello`](messaging.md#client--server-clienthello) as `unpaired_access.enabled`. A client that stops admitting unpaired access closes any connection relying on it with [`client/goodbye`](messaging.md#client--server-clientgoodbye) reason `'pairing_required'`.

When unpaired access is enabled, the client MAY send [`client/goodbye`](messaging.md#client--server-clientgoodbye) with reason `'restart'` and close an existing unpaired connection so the next `client/hello` advertises the updated setting.

On the server side, unpaired access is gated by **operator approval**, granted per [`client_id`](README.md#definitions): a server MUST NOT declare `'playback'` or activate roles on an [unpaired](README.md#definitions) connection to a client its operator has not approved. The operator grants approval through a dedicated approval control. A server MAY also take an operator action that clearly means to use the client, such as starting playback on it, as implied approval. Approval SHOULD persist, MUST be revocable by the operator, and MUST be discarded on a successful pairing. There is no wire flag on the server's side: it extends unpaired access simply by activating roles or declaring `'playback'` in [`server/activate`](messaging.md#server--client-serveractivate). The server MAY hold the connection at empty `activities`, ready to activate roles once approved, or to enter pairing.

While a client is unapproved, the server SHOULD identify and present it to the operator, including a client that rejected the server's connection under the [multiple-server rules](connection.md#multiple-servers-server-initiated). When presenting clients, a server MUST clearly distinguish those that are neither paired nor approved from those that are, so a new client claiming a familiar name cannot pass for an existing device. When an unapproved client offers pairing, the server MUST present it as a clearly available action for that client. For an approved client, pairing SHOULD stay available as an upgrade.

**Security:** Unpaired connections are vulnerable to **man-in-the-middle attacks**. The Sentinel PSK is a published constant, and in the unpaired case neither peer's static key is bound to a known device by any authenticated out-of-band exchange; an attacker on the local network may therefore impersonate either side. The Noise handshake still provides confidentiality and replay protection for the session itself, but offers no assurance about which peer it was established with.

### Pairing PSK flow

The Noise handshake completes using the pairing PSK, authenticating both sides. After the pairing `server/activate`, the client MUST send [`client/pair-init`](#client--server-clientpair-init) followed immediately by [`client/pair-finalize`](#client--server-clientpair-finalize), without waiting for a server response.

**Lifecycle:** The client's pairing PSK MUST be drawn from a [CSPRNG](README.md#definitions) per device and MUST NOT be a fixed default shared across devices, whether provisioned at manufacture or generated by the client. It persists across reboots and is per-client and long-lived: a successful pairing does not consume it (pairing produces a separate [long-term PSK](README.md#definitions)), so it can pair the client with any number of servers. The [pairing token](#pairing-token) is therefore a credential: anyone holding it can pair any server with the client at any time.

```mermaid
sequenceDiagram
    participant Client
    participant Server

    Note over Client,Server: Initial Noise handshake completes with the pairing PSK

    Server->>Client: server/hello (name)
    Client->>Server: client/hello (supported_pair_methods)
    Server->>Client: server/activate (activities=['pairing'], active_roles=[], pairing={method: 'pairing_psk'})
    Client->>Server: client/pair-init
    Client->>Server: client/pair-finalize (long_term_psk)
    Server->>Client: server/pair-finalize
    Note over Client,Server: Both sides persist the pairing record. Server re-handshakes to the new long-term PSK, then sends server/activate.
```

If a connection is already open under any other PSK - Sentinel or a [long-term PSK](README.md#definitions) - when the operator picks `'pairing_psk'`, the server first [re-handshakes](connection.md#re-handshake) to the pairing PSK before sending the `server/activate` shown above.

Two standing client obligations follow from this flow:

1. The client MUST keep its pairing PSK among its handshake PSK candidates at all times, not only while a pairing activity is running: the server's re-handshake to the pairing PSK succeeds only if the client already recognizes its `psk_id`.
2. Before sending [`client/pair-init`](#client--server-clientpair-init), the client MUST verify that the connection's matched PSK is the pairing PSK (the receiving side of the `pairing.method` invariant in [`server/activate`](messaging.md#server--client-serveractivate)); on mismatch it aborts with [`pair/abort`](#client--server-pairabort) reason `'method_not_supported'`.

**Pairing token:** A server needs both the [pairing PSK](README.md#definitions) and the client's `client_id` to select and verify the client's Noise identity. The two are distributed together in a version-0 [pairing token](#pairing-token):

```
payload = client_id (32 bytes) || pairing_psk (32 bytes) || id_version (1 byte)
```

- `client_id` - the raw 32 bytes whose base64url form is the [`client_id`](connection.md#identities).
- `pairing_psk` - the raw 32-byte [pairing PSK](README.md#definitions).
- `id_version` - the version of the [derivation](connection.md#identities) of `client_id`, the number in its `"sendspin-id-v2"` label. MUST be `2`, or `1` as [Version 1 connections](connection.md#version-1-connections) defines

The operator enters the token into the server to begin the flow. The pairing PSK MUST be exposed as the token, not the bare PSK. The server MUST reject a token with an `id_version` other than `1` or `2`. Before pairing, it MUST confirm the decoded `client_id` matches the one derived from the connection's [`client/init`](messaging.md#client--server-clientinit).

The reference vector for `client_id = 0x00 0x01 … 0x1f`, `pairing_psk = 0xe0 0xe1 … 0xff` and `id_version = 0x02`:

```
SP:0AAAQEAYEAUDAOCAJBIFQYDIOB4IBCEQTCQKRMFYYDENBWHA5DYP6BYPC4PSOLZXH5DU6V97M5XXO74HR6LZ7J5PW674PT6X37T6757YC
```

### Dynamic pairing code flow

Pairing with a per-session pairing code derived from the Noise handshake and emitted by the client via its out-channel, in one of two **emission formats** (the activation's [`format`](messaging.md#server--client-serveractivate)): `'digits'` - a decimal code the operator types into the server - or `'qr_code'` - a code rendered as a QR code that the operator scans into the server. Either way, a [PAKE](#pake) round authenticates both sides. Every attempt is gesture-gated by a [pairing window](#pairing-window).

```mermaid
sequenceDiagram
    participant Client
    participant Server

    Note over Client,Server: Initial Noise handshake completes with the Sentinel PSK

    Server->>Client: server/hello (name)
    Client->>Server: client/hello (supported_pair_methods)
    Note over Server: Operator picks dynamic pairing code
    Server->>Client: server/activate (activities=['pairing'], active_roles=[], pairing={method: 'dynamic_pairing_code', format: 'digits'|'qr_code'})
    opt no window open
        Client->>Server: client/pair-pending
        Note over Client: Operator opens pairing window
    end
    Client->>Server: client/pair-init (commit_B)
    loop until server_kc verifies
        Server->>Client: server/pair-init (nonce_A only in the first round)
        Note over Client: Derive pairing code from (h, nonce_A, nonce_B) in the first round, emit via out-channel
        Note over Server: Operator enters pairing code
        Server->>Client: server/pair-auth (pake_msg_1)
        Client->>Server: client/pair-auth (pake_msg_2)
        Server->>Client: server/pair-confirm (pake_msg_3, server_kc)
        Note over Client: Verify server_kc
        opt server_kc fails
            Client->>Server: client/pair-retry
        end
    end
    Client->>Server: client/pair-confirm (client_kc, wrapped_nonce_B)
    Note over Server: Verify client_kc, commit opening, and pairing code binding
    Note over Client: Sent back-to-back, no server response awaited
    Client->>Server: client/pair-finalize (wrapped_psk)
    Server->>Client: server/pair-finalize
    Note over Client,Server: Both sides persist the pairing record. Server re-handshakes to the new long-term PSK, then sends server/activate.
```

**Binding values:** The dynamic pairing code flow introduces three values across two messages that bind the pairing code to the underlying Noise handshake:

- `nonce_A` - 32 bytes drawn from a [CSPRNG](README.md#definitions) by the server, sent in the first round's [`server/pair-init`](#server--client-serverpair-init), base64url-encoded (43 characters).
- `nonce_B` - 32 bytes drawn from a [CSPRNG](README.md#definitions) by the client, kept private until [`client/pair-confirm`](#client--server-clientpair-confirm) reveals it as `wrapped_nonce_B`, [sealed under the PAKE key](#wrapping).
- `commit_B` - `SHA-512("sendspin-pair-commit-v1" || nonce_B)`, sent by the client in [`client/pair-init`](#client--server-clientpair-init) before any value from the server is known (64 bytes base64url-encoded, 86 characters). Locks the client's contribution to the pairing code derivation.

**Pairing code derivation:** Both formats derive the pairing code from the same digest of the Noise handshake hash `h` and the two nonces:

```
digest   = SHA-512("sendspin-pairing-code-derive-v1" || h || nonce_A || nonce_B)[0..31]

digits:   code_int = uint256_be(digest) mod 10^6
          code     = decimal(code_int) zero-padded to 6 digits
qr_code:  code     = digest[0..23]
```

The hash input is the UTF-8 bytes of the literal label `"sendspin-pairing-code-derive-v1"` (no separator, no NUL terminator) followed by `h` (64 bytes, raw), `nonce_A` (32 bytes, raw), and `nonce_B` (32 bytes, raw); the digest is the first 32 bytes of the SHA-512 output. In the `'digits'` format the 32-byte digest is interpreted as an unsigned big-endian 256-bit integer and reduced modulo 10^6, zero-padded on the left to exactly 6 ASCII digits. The pairing code bytes fed into the [PAKE](#pake) as `PRS` are these 6 ASCII digits - the same per-digit encoding as the static pairing code. In the `'qr_code'` format the pairing code is binary - the first 24 bytes of the digest - and the code bytes fed into the [PAKE](#pake) as `PRS` are these 24 raw bytes.

**Digits emission:** A client that displays the pairing code follows [Pairing code presentation](#pairing-code-presentation). A client that speaks it does so from audio it bundles itself - recordings or a synthesizer - and the server supplies none. A speaking client SHOULD use the best-matching language it supports, treating the server's [`languages`](messaging.md#server--client-serverhello) as the language priority list under [RFC 4647](https://www.rfc-editor.org/rfc/rfc4647#section-3.4) Lookup matching, and falling back to its own default when nothing matches. Spoken emission reads single digits in the [presentation groups](#pairing-code-presentation) and SHOULD leave a short gap between digits and a longer one between groups.

**QR-code emission:** In the `'qr_code'` format the client presents the pairing code as a version-1 [pairing token](#pairing-token) with the 24-byte code as its payload (39 body characters), rendered as a QR code. The server applies the token [decoding](#pairing-token) rules to operator input; the first 24 payload bytes are the entered pairing code.

The reference vector for `code = 0xe0 0xe1 … 0xf7`:

```
SP:14DQ6FY7E4XTOP9HJ5LV6Z3PO57YPD4XT6T97N5Y
```

**Forged emission:** The code authenticates the client only if the operator obtains it from the client's own pairing logic. Any server the client admits - [unpaired](#unpaired-access) or paired - can drive the same display or speaker through a role, so an attacker between the two can run the pairing itself and have the client show or speak the attacker's code as artwork or audio; the operator enters it, and the server pairs with the attacker. The client MUST therefore emit the code only during an attempt that a [pairing window](#pairing-window) gates, which holds its out-channels. The server cannot tell whether the client it talks to is the device the operator looks at, so for every dynamic attempt it MUST instruct the operator to trigger pairing on the device before reading the code, and that a code the device shows without that is not to be trusted.

**Application link:** A pairing code conveyed through `'app'` crosses a link between the client and the application that this specification does not secure; protecting it is left to whoever provides them. Pairing is then only as strong as that link: whoever can alter the code has the operator enter a code of their choosing, so the server pairs with them, and whoever can read it holds the code as the operator does.

**Client verification:** On receipt of [`server/pair-confirm`](#server--client-serverpair-confirm), the client verifies the confirmation tag `server_kc`. On failure the client answers with [`client/pair-retry`](#client--server-clientpair-retry) or [`pair/abort`](#client--server-pairabort); see [Rounds](#rounds). The binding values, and so the pairing code, are unchanged across rounds: a client that displays it keeps showing it, and a client that speaks it speaks it again in each round.

**Server verification:** When [`client/pair-confirm`](#client--server-clientpair-confirm) arrives, the server verifies, in this order:

1. Confirmation tag `client_kc`
2. `wrapped_nonce_B` [unwraps](#wrapping) to a `nonce_B` with `SHA-512("sendspin-pair-commit-v1" || nonce_B) == commit_B`
3. `derived_code(h, nonce_A, nonce_B) == code_entered`

A failed key confirmation results in [`pair/abort`](#client--server-pairabort) with reason `'pairing_code_mismatch'`. A `wrapped_nonce_B` that fails to decrypt, a recovered `nonce_B` that does not match `commit_B`, or an entered code that fails the binding check is a [protocol error](#protocol-errors). Any failure discards the received `wrapped_psk`. Only when all three checks pass does the server process [`client/pair-finalize`](#client--server-clientpair-finalize), [unwrapping](#wrapping) the PSK.

#### Rounds

An attempt runs **rounds** against the same pairing code. A round begins with [`server/pair-init`](#server--client-serverpair-init) and ends with the client's verification of `server_kc` from [`server/pair-confirm`](#server--client-serverpair-confirm), or with the attempt. Within it the client emits the code, the operator enters it, and a separate PAKE run - fresh secrets, its own `sid` - follows. On a verified `server_kc` the client continues with [`client/pair-confirm`](#client--server-clientpair-confirm). On failure the client either sends [`client/pair-retry`](#client--server-clientpair-retry), asking for another round, or ends the attempt with [`pair/abort`](#client--server-pairabort) reason `'pairing_code_mismatch'`. The client SHOULD retry, and MUST abort instead at the round limit. A retry keeps the attempt, its pairing code, and its running [attempt timeout](#entering-and-leaving-pairing) in place; the server begins the next round with a new `server/pair-init`.

Once a [pairing window](#pairing-window) has counted 20 rounds - the **round limit** - the client MUST abort rather than retry; the window is [exhausted](#pairing-window) and further attempts wait for a new one. A client MAY apply a lower limit, and MAY likewise abort rather than retry short of it.

The limit is not an error state - the method stays offered - and while it holds an attempt back the client sends [`client/pair-pending`](#client--server-clientpair-pending), optionally saying in `message` what it waits for.

The server MUST NOT send [`server/pair-auth`](#server--client-serverpair-auth) in a round until the operator has entered the pairing code in that round. After 20 rounds in an attempt the server MUST NOT begin another, and answers [`client/pair-retry`](#client--server-clientpair-retry) with [`pair/abort`](#client--server-pairabort) reason `'pairing_code_mismatch'`.

### Static pairing code flow

Pairing with a fixed pairing code. The operator types it into the server, where a [PAKE](#pake) round authenticates both sides. Every attempt is gesture-gated by a [pairing window](#pairing-window).

**Lifecycle:** The static pairing code is a fixed 8-digit value. A factory-provisioned pairing code MUST be drawn uniformly at random from a [CSPRNG](README.md#definitions) per device and MUST NOT be a fixed default shared across devices; a shared default would let anyone pair with any such device.

```mermaid
sequenceDiagram
    participant Client
    participant Server

    Note over Client,Server: Initial Noise handshake completes with the Sentinel PSK

    Server->>Client: server/hello (name)
    Client->>Server: client/hello (supported_pair_methods)
    Note over Server: Operator picks static pairing code
    Server->>Client: server/activate (activities=['pairing'], active_roles=[], pairing={method: 'static_pairing_code'})
    opt no window open
        Client->>Server: client/pair-pending
        Note over Client: Operator opens pairing window
    end
    Client->>Server: client/pair-init
    Note over Server: Operator enters static pairing code
    Server->>Client: server/pair-auth (pake_msg_1)
    Client->>Server: client/pair-auth (pake_msg_2)
    Server->>Client: server/pair-confirm (pake_msg_3, server_kc)
    Note over Client: Verify server_kc
    Client->>Server: client/pair-confirm (client_kc)
    Note over Server: Verify client_kc
    Note over Client: Sent back-to-back, no server response awaited
    Client->>Server: client/pair-finalize (wrapped_psk)
    Server->>Client: server/pair-finalize
    Note over Client,Server: Both sides persist the pairing record. Server re-handshakes to the new long-term PSK, then sends server/activate.
```

**Client verification:** On receipt of [`server/pair-confirm`](#server--client-serverpair-confirm), the client verifies the confirmation tag `server_kc`. On failure the client sends [`pair/abort`](#client--server-pairabort) with reason `'pairing_code_mismatch'`.

**Server verification:** When [`client/pair-confirm`](#client--server-clientpair-confirm) arrives, the server verifies the confirmation tag `client_kc` before processing [`client/pair-finalize`](#client--server-clientpair-finalize). On failure the server sends [`pair/abort`](#client--server-pairabort) with reason `'pairing_code_mismatch'` and discards the received `wrapped_psk`. On success it processes `client/pair-finalize`, [unwrapping](#wrapping) the PSK.

### Pairing window

A **pairing window** is a state in which the client has decided to accept pairing attempts. The window admits attempts only on the connection that carries its first, and closes on a completed pairing, cancellation by an operator gesture on the client, window-lifetime expiry, or a new opening gesture.

The window counts a static pairing code attempt when the client receives [`server/pair-auth`](#server--client-serverpair-auth), and a dynamic pairing code [round](#rounds) when it begins. It is exhausted once it has counted five static pairing code attempts, or at the [round limit](#rounds) in the dynamic pairing code flow: it stays open but admits no further attempts.

Drop of its connection frees an unexhausted window for another connection's first attempt. The window keeps its count of attempts and rounds.

An attempt is **gesture-gated** - the client withholds [`client/pair-init`](#client--server-clientpair-init) until a window is open - for every `'static_pairing_code'` and `'dynamic_pairing_code'` attempt.

**Pairing window mechanics:**

- **Opening the window:** An operator gesture on the client - a physical button press, a reset-pinhole press, a button combo, a specific power-cycle pattern, a shake or motion gesture, an action taken through a surface no server can drive, or any equivalent implementation-defined action. Gestures SHOULD be deliberate and hard to induce remotely.
- **Window lifetime:** From window opening, without pausing during attempts. Recommended 5 minutes. On expiry, the window closes silently. An attempt already in progress runs to its own end, but starting another requires a new pairing window.
- **Signal to the server:** The client sends [`client/pair-init`](#client--server-clientpair-init) once the window is open and the [`server/activate`](messaging.md#server--client-serveractivate) has arrived; while a gesture is awaited it signals [`client/pair-pending`](#client--server-clientpair-pending), optionally naming the gesture in `message`. The server MUST NOT send [`server/pair-auth`](#server--client-serverpair-auth) or [`server/pair-init`](#server--client-serverpair-init) until it has received `client/pair-init`.
- **Out-channel hold:** A client that offers `dynamic_pairing_code` MUST suspend all server-driven output, not only on the emitting out-channel, while a window is open or an attempt it gates is in progress, emitting nothing but pairing state: the code during a dynamic attempt, otherwise its pairing state, such as that it is waiting (see [Forged emission](#dynamic-pairing-code-flow)).

### Pairing code presentation

Grouping is presentation-only: the pairing code value is the contiguous digits, and separators never enter derivation, entry, or `PRS`. The 6-digit dynamic pairing code SHOULD be presented grouped `3-3`, the 8-digit static pairing code `4-4`, with a hyphen between groups (`123-456`, `1234-5678`). Servers SHOULD present matching grouped entry that makes the expected length evident (e.g., one slot per digit) and SHOULD strip separator characters (spaces, hyphens) from typed input.

### Pairing token

A **pairing token** is a single case-insensitive ASCII string carrying a pairing secret, which the operator transfers out of band (copy/paste, QR scan) from the client into the server. A token is a fixed `SP:` prefix, a version, and a base32-encoded body:

```
token = "SP:" || version || body
```

- `version` - a single alphanumeric character selecting the payload the body carries. This document defines version `0` - a [pairing PSK with the client identity](#pairing-psk-flow) - and version `1` - a per-session [dynamic pairing code](#dynamic-pairing-code-flow) in the `'qr_code'` emission format.

A payload becomes `body` by:

1. base32-encoding it per [RFC 4648](https://www.rfc-editor.org/rfc/rfc4648#section-6) (alphabet `A-Z`, `2-7`),
2. stripping the `=` padding, then
3. transliterating every `2` to `9`.

Tokens are drawn only from the QR code alphanumeric set (`0-9`, `A-Z`, `:`), so they render as compact QR codes and survive manual transcription. A QR code carries the token string verbatim, with no URI scheme or wrapper, so a scan and a copy/paste yield identical input.

Decoding reverses the transform and MUST be lenient with operator-supplied input:

1. Trim surrounding whitespace and upper-case it.
2. If present, strip a leading `SP:`. The first character is the `version`; reject an unrecognized version. An interface expecting a specific version rejects the others.
3. Transliterate every `9` back to `2`, re-pad with `=` to a multiple of 8 characters, and base32-decode into the payload.

A decoder MUST reject malformed input, including a payload shorter than its version defines. Payload bytes beyond those the version defines are reserved for future extension: a decoder MUST ignore them.

### PAKE

The code-based pairing flows use **CPaceOQUAKE** as the PAKE construction, defined in [draft-vos-cfrg-pqpake-05](https://datatracker.ietf.org/doc/draft-vos-cfrg-pqpake/05/). It runs CPace and then the ML-KEM-based PAKE OQUAKE, keyed by the CPace output. The server is the initiator and the client the responder. Sendspin uses a configuration of its own, defined under Section 9.6 of the draft:

- Identifier: `sendspin-cpaceoquake-x448-mlbuaskem1024`
- CPace-Group: `CPACE-X448-SHAKE256`
- CPace-Hash: SHAKE-256
- `Ny`: 56
- BUA-sKEM: ML-BUA-sKEM-1024
- PAKE-KDF: HKDF-SHA-512
- `Nr`: 64, `Nkc`: 32, `Nkey`: 32
- DST: the SHA3-256 hash of the identifier, `0xbfc947c1dd46a2c5a7ba16fd2a378964c9fcab6b92bbf08c5095cc2ac420012e`

Sendspin instantiates the inputs as follows:

- `PRS` - the pairing code as a byte string: the literal decimal digits as UTF-8 (e.g., `0x31 0x32 0x33 0x34 0x35 0x36 0x37 0x38` for the pairing code `"12345678"`), or in the `'qr_code'` emission format the raw 24-byte code.
- `sid` - the UTF-8 bytes `"sendspin-pair-pake-v1"` || `h` || `pairing_index` || `round`. `h` is the Noise handshake hash (64 bytes, raw) available immediately after Noise transport mode begins; `pairing_index` is the number of pairing [`server/activate`](messaging.md#server--client-serveractivate) messages sent since the last Noise handshake, encoded as a big-endian uint32 (4 bytes); `round` is the number of the [round](#rounds) within the attempt, 1 for the first - always 1 in the static pairing code flow - encoded as a big-endian uint32 (4 bytes).
- `public_context` - `EncodePublicContext(sid)`, with `U`, `S` and `extra` left out.
- `secret_context` - none.

The server runs `CPaceOQUAKE.Init` and `CPaceOQUAKE.InitiatorFinish`, the client `CPaceOQUAKE.Respond` and `CPaceOQUAKE.ResponderFinish`. The pairing message fields carry the protocol messages in the encoding of Appendix C of the draft, base64url-encoded without padding:

| Sendspin field | Carried in | CPaceOQUAKE value | Bytes | base64url length |
|---|---|---|---|---|
| `pake_msg_1` | [`server/pair-auth`](#server--client-serverpair-auth) | `init_msg` = `Ya` | 56 | 75 |
| `pake_msg_2` | [`client/pair-auth`](#client--server-clientpair-auth) | `resp_msg` = `Yb` \|\| `s` \|\| `T` \|\| `rho` | 1716 | 2288 |
| `pake_msg_3` | [`server/pair-confirm`](#server--client-serverpair-confirm) | `msg3` = `ct` \|\| `h` | 1600 | 2134 |

The **PAKE key** is the 32-byte key `SK` that `InitiatorFinish` and `ResponderFinish` return. CPaceOQUAKE has no confirmation tags of its own, so both sides derive the **confirmation tags** `server_kc` and `client_kc` from `SK`:

```
mac_key   = SHA-512("sendspin-pair-mac-v1" || sid || SK)
server_kc = HMAC-SHA-512(mac_key, "server")
client_kc = HMAC-SHA-512(mac_key, "client")
```

The hash input is the UTF-8 bytes of the literal label (no separator, no NUL terminator) followed by `sid` (raw) and `SK` (raw). The HMAC messages are the UTF-8 bytes `"server"` and `"client"`. Each tag is 64 bytes (86 characters).

**Note:** `ResponderFinish` returns a key whether or not the two sides used the same pairing code. The client learns the outcome from `server_kc`.

### Wrapping

In the code-based flows, two values cross the wire only sealed under the PAKE key: the new long-term PSK, carried as `wrapped_psk` in [`client/pair-finalize`](#client--server-clientpair-finalize), and - in the dynamic pairing code flow - the commitment opening `nonce_B`, carried as `wrapped_nonce_B` in [`client/pair-confirm`](#client--server-clientpair-confirm). Both sides derive a key per field:

```
K_wrap = SHA-512(label || sid || PAKE key)[0..31]
```

with `label` `"sendspin-pair-psk-wrap-v1"` for `wrapped_psk` and `"sendspin-pair-nonce-wrap-v1"` for `wrapped_nonce_B`. The hash input is the UTF-8 bytes of the literal label (no separator, no NUL terminator) followed by `sid` (the session id defined in [PAKE](#pake), raw) and the [PAKE key](#pake) (raw); `K_wrap` is the first 32 bytes of the output. To wrap, the client encrypts the 32-byte value with the AEAD of the connection's negotiated [cipher](connection.md#ciphers), key `K_wrap`, a 12-byte all-zero nonce, and empty associated data; the field carries the 48-byte ciphertext-plus-tag, base64url-encoded without padding (64 characters). To unwrap, the server decrypts with the same AEAD, key, and nonce, recovering the 32-byte value.

### Protocol errors

A condition during pairing that no conformant peer produces - a malformed or missing field, a PAKE message with the wrong length, a CPace share encoding a low-order point, a revealed nonce that does not match its commitment, an entered code that fails the binding check, a `wrapped_nonce_B` or `wrapped_psk` that fails to decrypt, a delivered long-term PSK equal to the Sentinel PSK or to the pairing PSK the connection is keyed by - is a **protocol error**: the detecting side closes the WebSocket without sending any application-level error message, and persists nothing.

### Client → Server: `client/hello` pair-method descriptor

`supported_pair_methods` in [`client/hello`](messaging.md#client--server-clienthello) is an object keyed by pairing method identifier. Each value is a descriptor object that advertises the kind of operator interaction the client expects so the server can render appropriate UX.

- `pairing_psk`: object
  - `locations?`: ('device' | 'leaflet' | 'operator')[]
- `static_pairing_code?`: object
  - `locations`: ('device' | 'leaflet' | 'operator')[]
- `dynamic_pairing_code?`: object
  - `out_channels`: ('display' | 'speaker' | 'app')[] - the channels through which the per-session pairing code is conveyed to the operator: the client's display, its speaker, or an external application. Empty if it is conveyed only through channels not listed here
  - `formats`: ('digits' | 'qr_code')[] - the [emission formats](#dynamic-pairing-code-flow) the client offers. Non-empty; `'qr_code'` requires an out-channel able to render a QR code

`locations` lists where the operator can find the method's configured secret: printed on the device, on a leaflet in the box, or set by the operator. An empty `locations` means the operator can find the secret somewhere not listed here. On `pairing_psk`, an absent `locations` means the [pairing token](#pairing-token) is not exposed to the operator and reaches a server without the operator's involvement: the server SHOULD NOT ask the operator for it. A printed pairing PSK MUST be rendered as a QR code of its pairing token.

A server MUST ignore a key it does not recognize - leaving its value unvalidated - and select only among the rest. It MUST likewise ignore unrecognized `formats`, `out_channels`, and `locations` values, treating a `dynamic_pairing_code` left with no recognized format as an unrecognized key, and an `out_channels` or `locations` left with no recognized value as empty. Identifiers not defined here are reserved for future revisions of this specification. As with [unimplemented roles](README.md#detecting-outdated-servers), servers SHOULD track ignored identifiers: they indicate the client speaks a newer revision than the server.

### Messages

The pairing messages below are listed in the order they appear in the dynamic pairing code flow (the most complete sequence). The static pairing code flow omits the [`server/pair-init`](#server--client-serverpair-init) and [`client/pair-retry`](#client--server-clientpair-retry) messages and the `commit_B` / `wrapped_nonce_B` fields; the pairing PSK flow additionally omits all `pair-pending`, `pair-auth`, and `pair-confirm` messages.

**Sequence violations:** A pairing message that is out of sequence for the selected method and current state - and not covered by the silent-discard rules in [Entering and leaving pairing](#entering-and-leaving-pairing) - is a [protocol error](#protocol-errors).

**Pairing index:** [`client/pair-pending`](#client--server-clientpair-pending), [`client/pair-init`](#client--server-clientpair-init), and a [`pair/abort`](#client--server-pairabort) from the client carry a `pairing_index` - the number of pairing [`server/activate`](messaging.md#server--client-serveractivate) messages received since the last Noise handshake. A value lower than the server's own count is a leftover from a superseded pairing and is discarded silently; a higher value is a [protocol error](#protocol-errors).

#### Client → Server: `client/pair-pending`

Reports that the client is holding back the selected attempt: no [pairing window](#pairing-window) is open, or the open one is exhausted. Sent immediately on receiving such a pairing [`server/activate`](messaging.md#server--client-serveractivate); [`client/pair-init`](#client--server-clientpair-init) follows once the client is ready. Does not start the [attempt](#entering-and-leaving-pairing) or its timeout. The server SHOULD surface the pending state and any `message` to the operator and apply its own timeout (see [Entering and leaving pairing](#entering-and-leaving-pairing)).

- `pairing_index`: integer - see [Pairing index](#messages)
- `message?`: string - a short [plain text](README.md#definitions) sentence for the operator, such as what to do to proceed, preferably in one of the server's [`languages`](messaging.md#server--client-serverhello). MUST be at most 200 bytes in UTF-8. It comes from an unauthenticated peer: the server shows it attributed to the device

#### Client → Server: `client/pair-init`

Starts the pairing [attempt](#entering-and-leaving-pairing). Sent once the pairing [`server/activate`](messaging.md#server--client-serveractivate) has arrived and the client is not [holding the attempt back](#client--server-clientpair-pending). The server MUST NOT send [`server/pair-auth`](#server--client-serverpair-auth) (static pairing code) or [`server/pair-init`](#server--client-serverpair-init) (dynamic pairing code) before receiving this message.

- `pairing_index`: integer - see [Pairing index](#messages); only a match starts the attempt
- `commit_B?`: string - `SHA-512("sendspin-pair-commit-v1" || nonce_B)` (64 bytes base64url-encoded, 86 characters), required in the [dynamic pairing code flow](#dynamic-pairing-code-flow), absent otherwise

#### Server → Client: `server/pair-init`

Begins a [round](#rounds) in the [dynamic pairing code flow](#dynamic-pairing-code-flow). In the first round it answers [`client/pair-init`](#client--server-clientpair-init) and carries the server's nonce; after [`client/pair-retry`](#client--server-clientpair-retry) it is sent without one.

- `nonce_A?`: string - 32 bytes drawn from a [CSPRNG](README.md#definitions), base64url-encoded (43 characters), required in the first round, absent otherwise. See [Dynamic pairing code flow](#dynamic-pairing-code-flow)

On the first round's message the client derives the pairing code. On each receipt it emits the code; the operator then types or scans it into the server.

#### Server → Client: `server/pair-auth`

Server's first PAKE message. Sent once the server has both received [`client/pair-init`](#client--server-clientpair-init) and obtained the pairing code from the operator. In the static pairing code flow the pairing code is available to the operator from the start; in the dynamic pairing code flow the client emits it after [`server/pair-init`](#server--client-serverpair-init).

- `pake_msg_1`: string - server's `init_msg` (56 bytes base64url-encoded, 75 characters). See [PAKE](#pake)

#### Client → Server: `client/pair-auth`

Client's PAKE message, sent in response to [`server/pair-auth`](#server--client-serverpair-auth).

- `pake_msg_2`: string - client's `resp_msg` (1716 bytes base64url-encoded, 2288 characters). See [PAKE](#pake)

#### Server → Client: `server/pair-confirm`

Server's last PAKE message and confirmation tag, sent after the server has derived the PAKE key from `pake_msg_2`.

- `pake_msg_3`: string - server's `msg3` (1600 bytes base64url-encoded, 2134 characters). See [PAKE](#pake)
- `server_kc`: string - server's confirmation tag (64 bytes base64url-encoded, 86 characters). See [PAKE](#pake)

On receipt, the client verifies `server_kc` before sending [`client/pair-confirm`](#client--server-clientpair-confirm); see [Dynamic pairing code flow](#dynamic-pairing-code-flow) / [Static pairing code flow](#static-pairing-code-flow).

#### Client → Server: `client/pair-retry`

Asks for another [round](#rounds) of a [dynamic pairing code flow](#dynamic-pairing-code-flow) attempt. Sent in place of [`client/pair-confirm`](#client--server-clientpair-confirm) when `server_kc` fails to verify and the client admits another round.

No payload fields.

#### Client → Server: `client/pair-confirm`

Client's confirmation tag, plus (in the dynamic pairing code flow) the sealed opening of the earlier commitment. In code-based pairing, the client sends [`client/pair-finalize`](#client--server-clientpair-finalize) immediately after this message without waiting for a server response.

- `client_kc`: string - client's confirmation tag (64 bytes base64url-encoded, 86 characters). See [PAKE](#pake)
- `wrapped_nonce_B?`: string - 48-byte [wrapping](#wrapping) of the preimage of `commit_B` sent earlier in [`client/pair-init`](#client--server-clientpair-init), base64url-encoded (64 characters), required in the [dynamic pairing code flow](#dynamic-pairing-code-flow), absent otherwise

On receipt, the server verifies before processing [`client/pair-finalize`](#client--server-clientpair-finalize); see [Dynamic pairing code flow](#dynamic-pairing-code-flow) / [Static pairing code flow](#static-pairing-code-flow).

#### Client → Server: `client/pair-finalize`

Delivers the long-term PSK established by this pairing. In flows that include a PAKE round, this message is sent immediately after [`client/pair-confirm`](#client--server-clientpair-confirm) without waiting for a server response, and carries the PSK [wrapped](#wrapping) under the PAKE key. In the [pairing PSK flow](#pairing-psk-flow), it is sent immediately after [`client/pair-init`](#client--server-clientpair-init) without waiting for a server response, carrying the PSK directly. Exactly one of the two fields is present.

- `long_term_psk?`: string - 43-character base64url-encoded 32-byte [long-term PSK](README.md#definitions) (no padding), required in the [pairing PSK flow](#pairing-psk-flow), absent otherwise
- `wrapped_psk?`: string - 64-character base64url-encoded 48-byte [wrapping](#wrapping) of the new [long-term PSK](README.md#definitions) (no padding), required in the code-based flows, absent otherwise

#### Server → Client: `server/pair-finalize`

Acknowledges that the server has persisted the pairing record. After receiving this message, the client persists its own record.

No payload fields.

#### Client ↔ Server: `pair/abort`

Aborts a pairing attempt, started or not. With reason `'concurrent_attempt'` the sender closes the connection after sending, otherwise the connection stays open. A `pair/abort` received after the receiver has itself ended the attempt has no effect. An unrecognized `reason` is not a protocol error.

- `pairing_index?`: integer - see [Pairing index](#messages), required if the client is the sender, absent otherwise
- `reason`: string - one of:
  - `'attempt_timeout'` (client) - the pairing attempt did not complete within the [attempt timeout](#entering-and-leaving-pairing)
  - `'concurrent_attempt'` (client) - another pairing attempt is already in progress with this client, or the client rejected this pairing (see [Multiple servers](connection.md#multiple-servers-server-initiated))
  - `'method_not_supported'` (client) - the server's activity set and `pairing.method` are not a permitted combination for the matched PSK, or `pairing.method` names a method the client does not currently offer, or `pairing.format` names an emission format the client does not currently offer
  - `'pairing_code_mismatch'` (client or server) - PAKE key-confirmation failed
  - `'user_cancelled'` (client or server) - operator aborted the pairing through a local UI
