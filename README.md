<!--
  GENERATED FILE - do not edit directly.
  README.md is generated from the split spec source .md files.
  Edit those, not this file. Enable the pre-commit hook once with
  `git config core.hooksPath .githooks` to keep README.md up to date
  automatically. See CONTRIBUTING.md for details.
-->

# The Sendspin protocol

Sendspin is a multi-room music experience protocol. The goal of the protocol is to orchestrate all devices that make up the music listening experience. This includes outputting audio on multiple speakers simultaneously, screens and lights visualizing the audio or album art, and wall tablets providing media controls.

This document is the normative specification. The non-normative [implementation guide](https://www.sendspin-audio.com/build/guide/) explains how to build a client or server on top of it, including the user experience around pairing.

## Licensing and trademarks

Sendspin is an open, royalty-free protocol that anyone may implement. This specification is licensed under the [Community Specification License 1.0](https://github.com/Sendspin/spec/blob/main/LICENSE.md), which includes a royalty-free patent license from every contributor for implementations of the specification within its [Scope](https://github.com/Sendspin/spec/blob/main/SCOPE.md). Contributions are accepted under the [Contributor License Agreement](https://github.com/Sendspin/spec/blob/main/CONTRIBUTOR-LICENSE-AGREEMENT.md).

Sendspin is a trademark of the Open Home Foundation. Implementing the protocol grants no right to use the Sendspin name or logo on commercial products; see [TRADEMARKS.md](https://github.com/Sendspin/spec/blob/main/TRADEMARKS.md).

THESE MATERIALS ARE PROVIDED “AS IS.” The Contributors and Licensees expressly disclaim any warranties (express, implied, or otherwise), including implied warranties of merchantability, non-infringement, fitness for a particular purpose, or title, related to the materials.  The entire risk as to implementing or otherwise using the materials is assumed by the implementer and user. IN NO EVENT WILL THE CONTRIBUTORS OR LICENSEES BE LIABLE TO ANY OTHER PARTY FOR LOST PROFITS OR ANY FORM OF INDIRECT, SPECIAL, INCIDENTAL, OR CONSEQUENTIAL DAMAGES OF ANY CHARACTER FROM ANY CAUSES OF ACTION OF ANY KIND WITH RESPECT TO THIS DELIVERABLE OR ITS GOVERNING AGREEMENT, WHETHER BASED ON BREACH OF CONTRACT, TORT (INCLUDING NEGLIGENCE), OR OTHERWISE, AND WHETHER OR NOT THE OTHER MEMBER HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

## <a id="normative-language"></a><a id="section-1"></a>1. Normative language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) when, and only when, they appear in all capitals, as shown here.

## <a id="protocol-overview"></a><a id="section-2"></a>2. Protocol overview

A typical session, from handshake through playback to disconnect:

```mermaid
sequenceDiagram
    participant Client
    participant Server

    Note over Client,Server: Noise handshake complete (see Communication)

    Server->>Client: server/hello (name)
    Client->>Server: client/hello (roles and capabilities)
    Server->>Client: server/activate (activities, active_roles)

    loop Continuous clock sync
        Client->>Server: client/time (client clock)
        Server->>Client: server/time (timing + offset info)
    end

    Note over Client,Server: Clock synchronization established
    Client->>Server: client/state (available: true, player: volume, muted)

    alt Stream starts
        Server->>Client: stream/start (codec, format details)
    end

    Server->>Client: group/update (playback_state, group_id, group_name)
    Server->>Client: server/state (metadata, controller, color)

    loop During playback
        alt Player role
            Server->>Client: binary Type 4 (audio chunks with timestamps)
        end
        alt Artwork role
            Server->>Client: binary Types 8-11 (artwork channels 0-3)
        end
        alt Visualizer role
            Server->>Client: binary Types 16-20 (loudness, beat, f_peak, spectrum, peak)
        end
    end

    alt Player changes preferred format
        Client->>Server: client/state (player: format)
        Server->>Client: stream/start (player: new format)
    end

    alt Seek operation
        Server->>Client: stream/clear (roles: [player, visualizer])
    end

    alt Track jump (skip to different track)
        Server->>Client: stream/clear (roles: [player, visualizer])
    end

    alt Controller role
        Client->>Server: client/command (controller: play/pause/seek/volume/switch/etc)
    end

    alt State changes
        Client->>Server: client/state (state and/or player changes)
    end

    alt Server commands player
        Server->>Client: server/command (player: volume, mute)
    end

    Server->>Client: stream/end (ends all role streams)

    alt Graceful disconnect
        Client->>Server: client/goodbye (reason)
        Note over Client,Server: Server initiates disconnect
    end
```

## <a id="definitions"></a><a id="section-3"></a>3. Definitions

- **Server** - orchestrates all devices, generates audio streams, manages players and clients, provides metadata
- **Client** - a device or application that can play audio, capture audio inputs, visualize audio, display metadata, display colors, or provide music controls. Has different possible roles (player, source, metadata, controller, artwork, visualizer, color). Every client has a unique identifier
  - **Player** - receives audio and plays it in sync. Has its own volume and mute state and preferred format settings
  - **Source** - captures audio from a local input and streams it to the server
  - **Controller** - controls the group this client is part of
  - **Metadata** - displays text metadata (title, artist, album, etc.)
  - **Artwork** - displays artwork images. Has preferred format for images
  - **Visualizer** - visualizes music. Has preferred format for audio features
  - **Color** - receives colors derived from the current audio
- **Group** - a group of clients. Each client belongs to exactly one group, and every group has at least one client. Every group has a unique identifier. Each group has the following states: list of member clients, volume, mute, and playback state
- **Multichannel group** - players that together play one multichannel layout, such as a stereo pair or a 5.1 system, each playing one or more of its channels. Unlike a group, a multichannel group is stored on each of its members and stays when a server restarts, so every server can find it. A server plays to a multichannel group by putting its available members in one group
- **Stream** - client-specific details on how binary data is formatted and sent in either direction. Each role's stream is managed separately. For server-to-client streams, each client receives its own independently encoded stream based on its capabilities and preferences. For players, the server sends audio chunks as far ahead as the client's buffer capacity allows. For artwork clients, the server sends album artwork and other visual images through the stream
- **CSPRNG** - a cryptographically secure pseudorandom number generator seeded with sufficient entropy ([RFC 4086](https://www.rfc-editor.org/rfc/rfc4086)); a hardware RNG qualifies while it runs under the conditions its documentation gives for cryptographic use
- **Identity** - the `client_id` or `server_id`, which identifies a client or server. It is [derived](#identities) from the static public keys of the [Noise](#encryption) handshake: an X448 key and an ML-KEM-1024 key. Persistent across reboots. The private keys MUST be drawn from a CSPRNG.
- **Long-term PSK** - a 32-byte pre-shared symmetric secret established during [pairing](#pairing) and mixed into the [Noise](#encryption) handshake state for every subsequent connection. MUST be drawn from a CSPRNG.
- **Pairing PSK** - a 32-byte symmetric secret used as the PSK in the [pairing PSK method](#pairing). It is always distributed alongside the client's `client_id`, which the server needs to verify the client identity. The operator enters it into the server as a [pairing token](#pairing-token), copied as text or scanned as a QR code. Distinct from the long-term PSK that pairing produces. MUST be drawn from a CSPRNG.
- **Pairing code** - a value used in code-based [pairing](#pairing) methods. The static-pairing-code method uses a fixed 8-digit decimal value; the dynamic-pairing-code method uses a per-session generated value, emitted as a 6-digit decimal code or as a QR code (see [Dynamic pairing code flow](#dynamic-pairing-code-flow)).
- **Factory reset** - returns a device to its manufactured state: credentials and settings the manufacturer provisioned (identity keypairs, pairing PSK, static pairing code, a calibrated [output delay](#client--server-clientstate-player-object)) are restored; everything accumulated since, pairing records included, is cleared.
- **Paired session** - a session keyed by a long-term PSK, meaning the client holds a pairing record for the server. Sessions keyed by the pairing PSK or the Sentinel PSK are **unpaired**, which limits the server to a pairing exchange, or to normal playback and control flows where [unpaired access](#unpaired-access) is enabled. Neither side sends this on the wire: both derive it from the PSK that matched during the [Noise](#encryption) handshake.
- **Plain text** - a string meant to be read by a person. A receiver MUST remove or replace control characters (`U+0000-U+001f` and `U+007f-U+009f`) in it, MUST NOT interpret it as links or markup, and MUST escape it when embedding it in a format that would.

## <a id="role-versioning"></a><a id="section-4"></a>4. Role versioning

Roles define what capabilities and responsibilities a client has. All roles use explicit versioning with the `@` character: `<role>@<version>` (e.g., `player@v1`, `controller@v1`). This role-version identifier MUST be at most 64 bytes of ASCII in 0x21-0x7e other than `"` and `\`.

This specification defines the following roles: [`player`](#player-messages), [`source`](#source-messages), [`controller`](#controller-messages), [`metadata`](#metadata-messages), [`artwork`](#artwork-messages), [`visualizer`](#visualizer-messages), [`color`](#color-messages). All servers MUST implement all versions of these roles described in this specification.

All role names and versions not starting with `_` are reserved for future revisions of this specification.

### <a id="priority-and-activation"></a><a id="section-4.1"></a>4.1. Priority and activation

Clients list roles in `supported_roles` in priority order (most preferred first). If a client supports multiple versions of a role, all SHOULD be listed: `["player@v2", "player@v1"]`.

The server activates at most one version per role family (e.g., one `player@vN`, one `controller@vN`) - the first match it implements from the client's list, or none if server policy declines to activate that family. A server MUST NOT activate a role or version the client did not list in `supported_roles`. The server reports activated roles in `active_roles`; clients MUST consult the activation state established by the `server/activate` messages they have received and refrain from sending commands or state for roles that aren't active.

Message object keys (e.g., `player?`, `controller?`) use unversioned role names. The server determines the appropriate version from the client's `active_roles`.

### <a id="detecting-outdated-servers"></a><a id="section-4.2"></a>4.2. Detecting outdated servers

Servers SHOULD track when clients request roles or role versions they don't implement (excluding those starting with `_`), or list a core version they don't implement in `versions`. This indicates the client supports newer role or core versions than the server and the server needs to be updated.

Roles are exchanged only after the handshake. A `client/init` whose `versions` holds no core version the server implements (a cipher or handshake change is itself a new core version) makes the [handshake](#failure-handling) abort before that, so only the core-version signal is available on that connection.

### <a id="application-specific-roles"></a><a id="section-4.3"></a>4.3. Application-specific roles

Custom roles outside the specification start with `_` and MUST include an explicit version when advertised (e.g., `_myapp_controller@v1`, `_custom_display@v1`). To avoid collisions between independent vendors, custom role names SHOULD include a vendor-specific prefix (e.g., `_vendorname_role`).

Their binary message types come from the unmanaged 192-255 range: an application-specific role's own definition assigns its types. Versions of one role family MAY share types, but a client MUST NOT advertise roles of different families that use the same type.

## <a id="protocol-evolution"></a><a id="section-5"></a>5. Protocol evolution

This section describes how future revisions of this specification can add standard protocol features, roles, and role versions. It does not grant additional permissions to [application-specific roles](#application-specific-roles).

Core and role versions define behavior as well as message formats. If a new feature is not selected, existing behavior MUST remain unchanged. A change that breaks an existing role's contract requires a new role version. A core change that breaks existing behavior requires a new core version unless it can apply only when both peers explicitly opt in.

Future revisions of this specification MAY add optional information if older receivers can ignore it without changing the message's meaning. If a new feature needs the receiver to behave differently, the sender MUST confirm support through role activation or an explicitly defined capability negotiation before relying on that behavior. Matching core versions, the peer's software version, and the absence of an error do not confirm support. New features SHOULD use role support objects for role-specific capabilities.

A feature that changes connection-wide behavior, such as admission or ownership, MUST define how both peers opt in and what happens if they do not. It MUST NOT break the protocol rules that apply to peers on other connections that have not opted in. Support for a role MUST NOT be taken as support for a separate connection-wide feature unless that role version explicitly includes it.

## <a id="establishing-a-connection"></a><a id="section-6"></a>6. Establishing a connection

Sendspin has two standard ways to establish connections: server-initiated and client-initiated. Server-initiated connections are RECOMMENDED as they provide standardized multi-server behavior.

Servers MUST support both methods described below. Clients MUST use exactly one of the two methods at a time, advertising or discovering accordingly.

Connections to an address advertised via mDNS MUST use plain `ws://`. The [Noise layer](#encryption) inside the WebSocket payloads provides confidentiality and integrity on every connection, and authenticates both sides on a [paired session](#definitions).

### <a id="server-initiated-connections"></a><a id="section-6.1"></a>6.1. Server-initiated connections

Clients announce their presence via mDNS using:
- Service type: `_sendspin._tcp.local.`
- Port: The port the Sendspin client is listening on (recommended: `8928`)
- TXT record: `path` key specifying the WebSocket endpoint, REQUIRED (recommended value: `/sendspin`)
- TXT record: `name` key specifying the friendly name of the client (OPTIONAL)

The server discovers available clients through mDNS and connects to each client via WebSocket using the advertised address and path. The server MUST NOT connect to an advertised loopback or unspecified address (including one in IPv4-mapped IPv6 form), or when the advertised `path` does not match the `path-absolute` rule of [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986#section-3.3). The server MUST NOT include an `Origin` header in the upgrade request. When it connects to an advertised address, the server MUST NOT follow an HTTP redirect it receives in response to the upgrade request.

The client MUST reject a WebSocket upgrade request to its Sendspin endpoint that carries an `Origin` header.

The TXT `name` SHOULD match the `name` the client sends in [`client/hello`](#client--server-clienthello). It is only a discovery-time hint; if the two differ, the `client/hello` value is authoritative. The TXT `name` is [plain text](#definitions).

Clients MUST NOT manually connect to servers while advertising `_sendspin._tcp`.

#### <a id="multiple-servers-server-initiated"></a><a id="section-6.1.1"></a>6.1.1. Multiple servers (server-initiated)

A client admits one connection at a time. It MAY admit more, as long as at most one admitted connection has `'playback'` in its [`activities`](#server--client-serveractivate) and at most one has `'pairing'`. One connection MAY have both.

Clients MUST persistently store the `server_id` of the server that most recently held an admitted connection while `'playback'` was among its `activities` (the **last-playback server**).

When a new server connects, the client lets the handshake complete before applying admission; the new connection is provisional until its first [admissible](#server--client-serveractivate) `server/activate` declares its activities. The client arbitrates that activation and every later one, and MUST NOT arbitrate an activation that is not [admissible](#server--client-serveractivate).

An activation conflicts with another admitted connection when it declares an activity, `'playback'` or `'pairing'`, that the other connection already has in its `activities`. An activation on a provisional connection also conflicts with an admitted connection with the same `server_id`, and wins against it regardless of the rules below. On a client that admits only one connection at a time, an activation on a provisional connection always conflicts with the admitted connection. A client MAY cap how many connections it admits at once. When a client is at its cap and an activation on a provisional connection conflicts with no admitted connection, it conflicts with each admitted connection with empty `activities` instead, and the client rejects it if there is none. The client compares the activating connection with each connection it conflicts with, classifying each by the highest-ranked activity in its `activities`, and the activating connection by those the activation declares, from highest to lowest:

- `'playback'`
- `'pairing'`

A connection with empty `activities` ranks lowest. The activating connection wins when it ranks higher or equal, and loses when it ranks lower. Two exceptions:

- A connection with a [pairing attempt](#entering-and-leaving-pairing) in progress is not displaced: the activating connection loses against it.
- When both connections have empty `activities`, the activating connection wins only if its `server_id` matches the last-playback server (and the other's does not).

The client applies an activation that conflicts with no connection or wins against every connection it conflicts with, admitting its connection if provisional, and displaces those connections. Otherwise it rejects the activating connection.

A provisional connection that has not sent an admissible `server/activate` within 30 seconds is dropped. Clients MAY cap how many provisional connections they hold at once, rejecting further incoming connections as if they were lower priority, or closing them without [`client/goodbye`](#client--server-clientgoodbye) before the initial Noise handshake completes.

A displaced connection receives [`client/goodbye`](#client--server-clientgoodbye) reason `'another_server'`. A rejected connection, provisional or admitted, receives [`client/goodbye`](#client--server-clientgoodbye) reason `'concurrent_attempt'` (or [`pair/abort`](#client--server-pairabort) reason `'concurrent_attempt'` if the rejected activation declares `'pairing'`). The client then closes the connection.

A server that already holds a connection to a client MUST NOT open another connection to it for pairing. It pairs on the existing connection instead.

### <a id="client-initiated-connections"></a><a id="section-6.2"></a>6.2. Client-initiated connections

If clients prefer to initiate the connection instead of waiting for the server to connect, the server MUST be discoverable via mDNS using:
- Service type: `_sendspin-server._tcp.local.`
- Port: The port the Sendspin server is listening on (recommended: `8927`)
- TXT record: `path` key specifying the WebSocket endpoint, REQUIRED (recommended value: `/sendspin`)
- TXT record: `name` key specifying the friendly name of the server (OPTIONAL)

Clients SHOULD discover the server through mDNS. A client that discovers the server initiates a WebSocket connection using the advertised address and path. The client MUST NOT connect to an advertised loopback or unspecified address (including one in IPv4-mapped IPv6 form), or when the advertised `path` does not match the `path-absolute` rule of [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986#section-3.3). When it connects to an advertised address, the client MUST NOT follow an HTTP redirect it receives in response to the upgrade request.

The TXT `name` SHOULD match the `name` the server sends in [`server/hello`](#server--client-serverhello). It is only a discovery-time hint; if the two differ, the `server/hello` value is authoritative. The TXT `name` is [plain text](#definitions).

Clients MUST NOT advertise `_sendspin._tcp` while using client-initiated connections.

#### <a id="multiple-servers-client-initiated"></a><a id="section-6.2.1"></a>6.2.1. Multiple servers (client-initiated)

Unlike server-initiated connections, servers cannot reclaim clients by reconnecting. How clients handle multiple discovered servers, server selection, and switching is implementation-defined.

**Note:** After this point, Sendspin works independently of how the connection was established.

## <a id="encryption"></a><a id="section-7"></a>7. Encryption

All Sendspin connections are encrypted with the [Noise Protocol Framework](https://noiseprotocol.org/noise.html). A [paired session](#definitions) also authenticates both sides, and the [Sentinel PSK](#pre-shared-key) provides no authentication on its own.

### <a id="pattern"></a><a id="section-7.1"></a>7.1. Pattern

Sendspin uses the `KKpsk2` Noise pattern with ML-KEM-1024 ([FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)) key encapsulation added, see [Handshake](#handshake). All static keys are known to both parties before the handshake, because [`client/init`](#client--server-clientinit) and [`server/init`](#server--client-serverinit) carry them in `keys`. A [pre-shared key](#pre-shared-key) is mixed in at the end of the handshake's second message.

The **server is the Noise initiator**, the **client is the Noise responder**, regardless of which side initiated the WebSocket connection.

**Security properties:** The confidentiality and authentication of a [paired session](#definitions) rest on its [long-term PSK](#definitions): they hold against an attacker who can break X448 and ML-KEM-1024 but does not hold the PSK. The following hold unless the attacker breaks both X448 and ML-KEM-1024:

- The confidentiality of the first handshake message's payload, which is encrypted before the PSK is mixed in.
- Forward secrecy, provided by the ephemeral keys in each handshake: compromise of static keys or the PSK does not retroactively decrypt prior sessions' transport traffic (the exception is the first handshake message's payload, recoverable with the client's static keys).
- Against a passive attacker, the confidentiality of a session keyed by the [Sentinel PSK](#pre-shared-key), whose value is public.
- On a session keyed by the Sentinel PSK, the proof that a peer holds the static keys of its `client_id` or `server_id`. The [operator approval](#unpaired-access) of a client and the [credential-mismatch signal](#sentinel-fallback) rely on it.
- The secrecy of a [pairing code](#definitions) used in code-based [pairing](#wrapping), and of the long-term PSK that pairing delivers. An attacker who recorded a pairing attempt recovers the pairing code, and any PSK it delivered, with one break of X448 and one of ML-KEM-1024 per guess. The exception is the `'qr_code'` [emission format](#dynamic-pairing-code-flow), whose 24-byte pairing code is beyond guessing. A recovered static pairing code stays valid for later pairings.
- Against another holder of the [pairing token](#pairing-token), the client's authentication to the server and the secrecy of the long-term PSK delivered in the [pairing PSK flow](#pairing-psk-flow).

Replay protection is provided by Noise's per-direction transport counter; a repeated or out-of-order ciphertext fails AEAD decryption and aborts the connection.

### <a id="ciphers"></a><a id="section-7.2"></a>7.2. Ciphers

The cipher is the `<cipher>` part of the Noise protocol name of the [handshake](#handshake). Sendspin defines two:

- `'ChaChaPoly'` - software-friendly cipher
- `'AESGCM'` - hardware-accelerated cipher (AES-NI / ARMv8 Crypto Extensions)

Servers MUST support both ciphers. Clients MUST support at least one.

The client picks one cipher and announces it in [`client/init`](#client--server-clientinit); since servers are required to support every cipher, no negotiation is needed.

### <a id="handshake"></a><a id="section-7.3"></a>7.3. Handshake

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

### <a id="identities"></a><a id="section-7.4"></a>7.4. Identities

The `client_id` and `server_id` are the routing/persistence identifiers of the client and server. Each is derived from the static public keys that side uses in the Noise handshake, an X448 key and an ML-KEM-1024 key. They are not sent: [`client/init`](#client--server-clientinit) and [`server/init`](#server--client-serverinit) carry the public keys in `keys`, and each side derives its own identifier from its public keys and the other side's from the `keys` it received:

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

The private keys MUST be drawn from a [CSPRNG](#definitions) per device and MUST NOT be a fixed default shared across devices.

**Key rotation:** Each side's static keypairs are intended to be long-lived; the identifiers are derived from the public keys, so rotating a keypair changes the identity. A server that rotates a static keypair (e.g., reprovisioned hardware, migrated host, lost private key) appears to clients as a different server. Operators who want to preserve identity across server moves must preserve the server's static private keys (e.g., as part of the server's backup/restore set).

### <a id="pre-shared-key"></a><a id="section-7.5"></a>7.5. Pre-shared key

The PSK is mixed into the handshake state at the end of the second handshake message (the `psk2` modifier). The transport-mode keys derived after the handshake therefore include the PSK, but the first handshake message's payload (sent by the server) is encrypted without the PSK mixed in.

To let the client select the right PSK before the PSK must be mixed in, the server includes a `psk_id` and a `psk_category` in the first handshake message's payload. The identifier is a 43-character base64url-encoded value (no padding) of the first 32 bytes of a SHA-512 output, derived deterministically from the PSK:

```
psk_id = base64url(SHA-512("sendspin-psk-id-v1" || PSK)[0..31])
```

The label is the UTF-8 byte sequence of the literal characters shown (no NUL terminator, no surrounding quotes); `||` denotes byte concatenation and `[0..31]` the first 32 bytes. The same formula applies to all three PSK categories (long-term, pairing, Sentinel); the client stores each of its PSKs tagged with its category. `psk_category` declares which category the server is using the referenced PSK as - `'lt'` (long-term), `'pr'` (pairing), or `'sn'` (Sentinel) - so a match binds both sides to the same category, which determines how to proceed. The handshake is the same in all three cases; only the PSK input differs.

The **Sentinel PSK** is a published constant used as the PSK input whenever no other PSK applies. It provides no authentication on its own (its value is public); authentication, when needed, is established later during [Pairing](#pairing). The Sentinel value is:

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

Each [long-term PSK](#definitions) is persisted in a [pairing record](#pairing-records) alongside the server's `server_id`. After a `psk_id` match, the client verifies that the matched PSK's stored `server_id` equals the one derived from [`server/init`](#server--client-serverinit); mismatch fails the handshake.

### <a id="sentinel-fallback"></a><a id="section-7.6"></a>7.6. Sentinel fallback

A `psk_id` lookup miss means the server referenced a credential the client cannot use: the client lost its pairing record (e.g., a [factory reset](#definitions), [eviction](#pairing-records), or storage failure), an interrupted [pairing finalize](#server--client-serverpair-finalize) left the client without the record the server persisted, or the client holds the referenced PSK under a different category than the declared `psk_category`. On a lookup miss in the initial handshake the client completes the second handshake message with the Sentinel PSK instead of failing. The fallback applies only there: a miss during a [re-handshake](#re-handshake), and a failed stored-`server_id` post-match check (a misbinding, not a miss), fail the handshake as before.

The server verifies the second handshake message against the PSK its first message referenced. If that fails and the referenced PSK was not the Sentinel, it verifies the same message against the Sentinel PSK before treating the handshake as failed. A second message that validates under the Sentinel is an authenticated **credential-mismatch signal**: the handshake authenticates the client's static key, so the signal proves its holder could not use the referenced PSK. The signal alone MUST NOT cause either side to remove or replace a record.

The session proceeds as an ordinary [unpaired](#definitions) Sentinel-keyed one, except that the server MUST NOT activate roles or declare the `'playback'` activity while its pairing record exists - the session carries a [pairing](#pairing) exchange or stays idle. The server SHOULD surface the mismatch to its operator and offer re-pairing, which replaces the record and restores normal service.

### <a id="prologue"></a><a id="section-7.7"></a>7.7. Prologue

The prologue mixed into the Noise handshake state on both sides is the concatenation of the exact bytes of [`client/init`](#client--server-clientinit) followed by the exact bytes of [`server/init`](#server--client-serverinit), as transmitted on the wire (the JSON-encoded UTF-8 message body, without the WebSocket framing). This binds the cleartext init exchange to the handshake; tampering causes the handshake to fail.

Both sides MUST hash the raw message bytes exactly as sent and received, not a re-encoding of the parsed message.

### <a id="failure-handling"></a><a id="section-7.8"></a>7.8. Failure handling

A server-side failure decided from the cleartext [`client/init`](#client--server-clientinit) alone - a `versions` with no supported entry, an unknown `cipher`, or a message that is not valid JSON of the defined shape - is an **init failure**: the server MUST send [`server/error`](#server--client-servererror) with the matching reason, then close the connection. The message is unauthenticated, so even a recognized reason is only a hint for logging and operator display, and the client treats an unrecognized one as [plain text](#definitions).

A `client/init` that parses as JSON of the message envelope and whose `versions` is a non-empty array of integers, none of which the server implements, is `'unsupported_version'` regardless of its other payload fields, since a future version may define a different shape. Every other shape failure, including input that is not valid JSON, is `'malformed'`; `cipher` is checked after `versions`, then the remaining fields. A server that closes the connection on a `client/init` beyond a [size or nesting limit](#communication), or on one with a [repeated key](#communication), does so as an init failure with reason `'malformed'`.

Every other handshake-phase failure - a client-side rejection of `server/init`, a handshake timeout, a malformed inner `noise/handshake` payload, any cleartext handshake message other than `client/init` beyond a size or nesting limit or with a repeated key, a `psk_id` lookup miss without the [Sentinel fallback](#sentinel-fallback), Noise AEAD failure, AEAD failure once in transport mode, or a cleartext message received after switching to transport mode - is a **silent failure**: the detecting side closes the connection without sending any further message.

Implementations SHOULD apply a timeout (e.g., 30 seconds) for each side to receive the next expected message during the prologue and Noise-handshake phases.

### <a id="re-handshake"></a><a id="section-7.9"></a>7.9. Re-handshake

The server MAY rerun the Noise handshake in transport mode to swap session keys without closing the WebSocket - typically to promote the session to paired after a successful [pairing](#pairing) or to switch from Sentinel to a pairing PSK. The server SHOULD re-handshake to rotate session keys on long-running connections.

The server initiates, as in the original handshake. The two [`noise/handshake`](#client--server-noisehandshake) messages are sent as encrypted binary messages inside the current channel; `psk_id` and `psk_category` in noise message 1 select the PSK for the new session. `client/init` and `server/init` are not re-sent - the core version, the static keys, `client_id`, `server_id`, and `cipher` carry over. The new handshake's prologue is the prior handshake's hash `h`. Once the new keys are in place, the server MUST send [`server/activate`](#server--client-serveractivate) as its first message under the new keys. Neither [`server/hello`](#server--client-serverhello) nor [`client/hello`](#client--server-clienthello) is re-sent. That activation is a subsequent one on the same connection. The activation rules, including those for omitted `active_roles`, apply under the newly matched PSK.

The server MUST NOT start new application messages after sending Noise message 1, nor the client after receiving it, except for the handshake, `server/activate`, and [`client/goodbye`](#client--server-clientgoodbye). This restriction ends when the server sends, or the client receives, the new `server/activate`.

The server MUST tolerate valid old-key application messages received before Noise message 2, since the client may have sent them before receiving message 1. It MUST handle them as if the re-handshake had not started, with three exceptions for those received after it sent Noise message 1:

- Anything it sends as a result waits until after the new `server/activate`.
- It MUST discard [pairing messages](#messages) without processing or responding.
- It MAY discard [`client/time`](#client--server-clienttime) in the same way.

Connection state, such as open streams with their buffered data or the [time filter](#clock-synchronization), persists across a re-handshake; only the session keys and what the handshake itself derives change.

### <a id="version-1-connections"></a><a id="section-7.10"></a>7.10. Version 1 connections

Core version `1` is defined by the [1.0.0 release](https://github.com/Sendspin/spec/tree/1.0.0) of this specification. A connection whose [`version`](#server--client-serverinit) is `1` follows that release. Of this document, only the rules that name version 1 connections apply to it.

Clients and servers MUST implement version 2. A server SHOULD also implement version 1, and a client MAY. The client lists `2` in the `versions` of every [`client/init`](#client--server-clientinit), and MUST NOT leave it out after a failed connection or a [`server/error`](#server--client-servererror).

The **X448 identifier** of a client or server is its `client_id` or `server_id` on a version 1 connection. It is derived from its X448 public key alone:

```
X448 identifier = base64url(SHA-512("sendspin-id-v1" || x448 public key)[0..31])
```

The reference vector for `x448 = 0x00 0x01 … 0x37`:

```
X448 identifier = 0x08b4ccf016838769a2d738a12ffddb8d816ecb396e67614e7253f03298311a86
                = base64url "CLTM8BaDh2mi1zihL_3bjYFuyzluZ2FOclPwMpgxGoY"
```

**Identifier migration:** A client or server that implemented version 1 before version 2 MUST keep its X448 keypair. What the other side stored under its X448 identifier, such as a [pairing record](#pairing-records), an [operator approval](#unpaired-access) or the [last-playback server](#multiple-servers-server-initiated), then moves to the `client_id` or `server_id` it has on version 2 connections. The move applies only to a side that implements version 1 or once did:

- In the handshake of a version 2 connection, a side that finds nothing stored under the other side's `client_id` or `server_id` looks under the other side's X448 identifier instead. A matched PSK's stored `server_id` that equals the server's X448 identifier passes the client's [post-match check](#pre-shared-key).
- When the handshake completes, the side MUST move what it found under the X448 identifier to that `client_id` or `server_id`, leaving nothing behind. If a pairing record is among it, the side MUST NOT move anything unless the handshake completed under that record's long-term PSK.
- A [pairing](#pairing) that completes on the connection replaces a pairing record that the side found under the X448 identifier. The side then MUST move the rest in the same way.

The handshake completes for the server when Noise message 2 validates, and for the client when it receives [`server/hello`](#server--client-serverhello).

**Pairing tokens:** A [pairing token](#pairing-token) whose `id_version` is `1` carries the client's X448 identifier as its `client_id`. A token fixed before the client implemented version 2 is one, and a client that implements version 1 MAY expose one next to its token with `id_version` `2`. On a version 2 connection, the server treats the decoded `client_id` of such a token as matching the connection's `client_id` when it matches the client's X448 identifier.

**Pairing without ML-KEM-1024:** A server MUST NOT send the pairing [`server/activate`](#server--client-serveractivate) unless its operator has confirmed the pairing, when either of these holds:

- The connection is a version 1 connection.
- The pairing token's `id_version` is `1`.

Before the operator confirms, the server MUST tell the operator that the pairing lacks the protection of ML-KEM-1024. When the pairing token's `id_version` is `1` on a version 2 connection, it MUST also tell the operator to enter the client's token whose `id_version` is `2` instead, if the client has one.

**Security properties:** On a version 2 connection the following rest on X448 alone:

- Against another holder of a [pairing token](#pairing-token) whose `id_version` is `1`, the client's authentication to the server.
- The move of what a side stores under the other side's X448 identifier, when no pairing record is among it, in an identifier migration.
- Against a party able to complete a pairing, the replacement of a pairing record that a side stores under the other side's X448 identifier.
- The secrecy of a [static pairing code](#static-pairing-code-flow) that was used in a pairing attempt on a version 1 connection.

## <a id="communication"></a><a id="section-8"></a>8. Communication

Once the WebSocket connection is established, the client and the server perform an initial handshake before exchanging application data:

1. Client → Server: [`client/init`](#client--server-clientinit) (cleartext)
2. Server → Client: [`server/init`](#server--client-serverinit) (cleartext)
3. Server → Client: [`noise/handshake`](#client--server-noisehandshake) - Noise message 1 (cleartext)
4. Client → Server: [`noise/handshake`](#client--server-noisehandshake) - Noise message 2 (cleartext)
5. Both sides switch to Noise transport mode. From this point, all Sendspin application data is sent as WebSocket binary messages whose payloads are Noise transport messages.
6. Server → Client: [`server/hello`](#server--client-serverhello) (encrypted)
7. Client → Server: [`client/hello`](#client--server-clienthello) (encrypted)
8. Server → Client: [`server/activate`](#server--client-serveractivate) (encrypted)

The server MUST NOT send other Sendspin messages until it sends the initial [`server/activate`](#server--client-serveractivate), except for [`server/error`](#server--client-servererror) sent in place of `server/init` on an init failure. The client MUST NOT send other Sendspin messages until it receives that activation, except that it MAY send an encrypted [`client/goodbye`](#client--server-clientgoodbye) once the initial Noise handshake has completed. Silent failures defined in [Failure handling](#failure-handling) still close the connection without sending any further message. See [Encryption](#encryption) for cryptographic details.

Cleartext handshake messages (`client/init`, `server/init`, `noise/handshake`, `server/error`) are each sent as one complete WebSocket **text** message containing JSON. Each MUST NOT exceed 16384 bytes of UTF-8 JSON. A receiver MAY close the connection on one that exceeds this limit or a lower limit of its own. A lower limit SHOULD still fit every valid message the receiver can receive. A server MUST NOT apply a lower limit to `client/init`. After the encrypted channel is established, all messages are sent as WebSocket **binary** messages carrying Noise transport messages.

WebSocket messages may span multiple RFC 6455 frames. Sendspin operates only on complete WebSocket messages. This WebSocket fragmentation is distinct from Sendspin [fragmentation](#fragmentation).

WebSocket control frames (Ping, Pong, Close; RFC 6455) are not Sendspin messages: they remain valid at any time, are not encrypted at the Noise layer, and Ping/Pong is the expected connection-liveness mechanism.

In field definitions, `?` indicates an optional field (e.g., `field?`: type means the field may be omitted). A field whose definition makes it required under a condition (e.g., "required if `source` is not `'none'`") is required when the condition holds. For a field defined as `integer`, the JSON type is a number whose value has no fractional part, such as `48000` or `48000.0`. `null` is not a valid value of any field: a sender omits an optional field instead.

All JSON messages have a `type` field identifying the message and a `payload` object containing message-specific data. The payload structure varies by message type and is detailed in each message section below.

**Nesting limit:** A JSON message, and the JSON payload inside a [Noise handshake message](#client--server-noisehandshake), MUST NOT nest deeper than 10 levels, where the root object is level 1 and each nested object or array adds one. A receiver MUST NOT reject either for its depth within this limit and MAY close the connection on one that exceeds it.

**Repeated keys:** A sender MUST NOT send a JSON object that has the same key more than once. A receiver MUST either use the last value given for the key, or treat the object as a protocol error and close the connection.

**Message type prefixes:** The prefix before the `/` in a message `type` identifies a group of messages. `client/` and `server/` name the sender. `stream/` groups the messages that control a binary channel from the server to the client, and `client-stream/` those that control a binary channel from the client to the server; the two kinds of channel are independent and have separate lifetimes. `group/`, `pair/`, and `noise/` name a subject. Only `client/`, `server/`, and `client-stream/` imply a direction; for every other prefix each message's definition gives it.

**Forward compatibility:** Clients and servers MUST ignore unrecognized `payload` fields (keys not defined for the message) rather than treating them as an error. Clients and servers MUST NOT send fields the specification does not define for the message, other than the `_`-prefixed [application-specific role](#application-specific-roles) objects a message explicitly permits, or support objects in `client/hello` for advertised application-specific role versions (e.g., `player@_experimental_support`).

Clients and servers MUST ignore JSON messages with an unrecognized `type`, provided the message is a valid JSON object with a `type` string and a `payload` object. They MUST also ignore binary messages whose type they do not implement. These rules apply after the server sends, or the client receives, the initial [`server/activate`](#server--client-serveractivate).

During [re-handshake](#re-handshake), these ignore rules apply only to messages allowed by the re-handshake rules, including valid messages encrypted with the previous session keys and received by the server before Noise message 2.

Before sending messages or fields for a feature added by a future revision of this specification, or a value outside a range or length limit an earlier revision defined, senders MUST confirm support through role activation or explicit capability negotiation. The same holds for a value of a JSON type an earlier revision did not define for the field, and for a message without a field an earlier revision required. The feature's specified negotiation fields are exempt from this requirement. Optional informational fields added by this specification to existing messages are also exempt if older receivers can ignore them without changing the message's meaning. Not receiving an error does not prove that the receiver understood or acted on the message. Future revisions of this specification MAY define negotiation fields in existing messages that older receivers can ignore. See [Protocol evolution](#protocol-evolution).

Noise authentication and the validation, direction, and sequencing rules for recognized messages still apply. A binary message type the receiver implements is still recognized when its role is inactive. An unrecognized value in a known field follows that field's rules, not the rule for ignoring unrecognized fields.

Where a field or an array entry has a fixed set of permitted strings, any other string is a value outside its fixed range, both for confirming support and for the **Invalid fields** rule. This does not apply to a field or message with its own rule for unrecognized values.

**Invalid fields:** A recognized message that lacks a required field, has a field whose JSON type does not match its definition, or has a field value outside the fixed range or length limit its definition gives is a protocol error: the receiver MUST close the connection. A field or message with its own rule for such a case follows that rule instead. An object, entry, or message that another rule tells the receiver to ignore or to treat as absent is left unvalidated.

Message format example:

```json
{
  "type": "stream/start",
  "payload": {
    "server_transmitted": 1234567890,
    "player": {
      "codec": "opus",
      "sample_rate": 48000,
      "channels": 2,
      "bit_depth": 16
    },
    "artwork": {
      "channels": [
        {
          "source": "album",
          "format": "jpeg",
          "width": 800,
          "height": 800
        }
      ]
    }
  }
}
```

WebSocket binary messages are used to send JSON payloads, audio chunks, media art, and visualization data. Each complete binary message carries exactly one Noise transport message; after AEAD decryption, the first byte is a uint8 representing the message type. Throughout this specification, bit 0 refers to the least significant bit.

Receivers that discard a binary role payload MUST still process Noise messages, follow the fragmentation rules below, and perform the role's required message checks.

### <a id="binary-message-type-structure"></a><a id="section-8.1"></a>8.1. Binary message type structure

The first byte of every decrypted binary message is its **binary message type**. A binary message whose AEAD plaintext is empty is a protocol error: the receiver MUST close the connection. So is a message of type `0` whose body is not a valid UTF-8 JSON object with a `type` string and a `payload` object. Types are assigned from the table below; each role's binary message definitions name the exact types it uses.

| Types | Assignment |
|---|---|
| 0 | JSON message body (UTF-8) |
| 1 | [Fragmentation](#fragmentation) |
| 2-3 | Reserved for future use |
| 4-7 | Player role |
| 8-11 | Artwork role |
| 12-15 | Source role |
| 16-23 | Visualizer role |
| 24-191 | Reserved for future roles |
| 192-255 | Available for use by [application-specific roles](#application-specific-roles) |

Future roles will be allocated aligned blocks of 4 or 8 types from the reserved 24-191 range.

**Note:** Role versions share the same binary message types (e.g., `player@v1` and `player@v2` both use types 4-7).

### <a id="fragmentation"></a><a id="section-8.2"></a>8.2. Fragmentation

A single Noise transport message is limited to 65535 bytes by the Noise specification. Both defined ciphers use a 16-byte AEAD authentication tag, and the message type byte occupies the first byte of the AEAD plaintext, so the application payload per Noise transport message is at most 65535 − 16 − 1 = 65518 bytes. Larger messages MUST be split across multiple WebSocket binary messages using the fragment message type.

**Wire format (inside the AEAD-protected plaintext of each fragment message):**

- First fragment: `[1][flags][orig_type][data]`
- Subsequent fragments: `[1][flags][data]`

`flags` is a uint8. Bit 1 is set on the first fragment of a message and bit 0 on the last. Bits 2-7 are reserved and MUST be zero.

The concatenated `data` from all fragments yields the original message's payload (the bytes that would have followed the message type byte in a non-fragmented message of type `orig_type`).

**Constraints:**

- Only one fragmented message may be in flight at a time per direction. A sender MUST finish a fragmented message with a last fragment before sending any other binary message in that direction, whether fragmented or not.
- Senders SHOULD NOT fragment messages that fit in a single Noise transport message.
- A sender MUST NOT use `1` as `orig_type`.

**Receiver behavior:** maintain a single reassembly buffer along with the in-flight `orig_type`. On a first fragment, read `orig_type` from byte 2 and start a new buffer with its `data`; on any other fragment, append its `data` to the buffer. When bit 0 is set, dispatch the buffer as a single message of type `orig_type` and clear it. A receiver MAY close the connection when the concatenated `data` received so far exceeds a limit it chooses. The limit SHOULD be large enough that no valid message it can receive exceeds it.

The [ignore rules](#communication) also apply to fragmented messages. If the receiver does not implement `orig_type`, it MAY discard each fragment's `data` instead of allocating a reassembly buffer. It MUST still authenticate every Noise transport message, track the fragment sequence, and enforce the malformed-sequence rules below. The last fragment clears the sequence state. The discarded message is not dispatched.

**Malformed sequences** are protocol errors; the receiver MUST close the connection. They are: a first fragment received while a fragmented message is in flight, a non-first fragment received with none in flight, a non-fragment binary message received while a fragmented message is in flight, a nonzero reserved flag bit, an `orig_type` of `1`, a fragment missing its `flags` byte, and a first fragment missing its `orig_type` byte.

## <a id="clock-synchronization"></a><a id="section-9"></a>9. Clock synchronization

Clients send `client/time` messages to maintain an accurate mapping between their clock and the server's clock. Clients MUST send them in bursts, sending each message after the reply to the previous one arrives. When a reply does not arrive within a timeout the client chooses, the burst ends there. A burst is **valid** when it has at least 8 messages and none of its replies timed out. Clients MUST feed the filter only from valid bursts, and from each only its measurement with the lowest [`max_error`](#time-filter) above 0. Consecutive bursts MUST start no more than 10 seconds apart. Servers MUST NOT close the connection solely because a client's bursts break these rules. A server MAY drop a `client/time` request while its reply to an earlier `client/time` is still waiting to be sent.

Binary audio chunks contain timestamps in the server's time domain indicating when the audio should be played. Clients MUST use the [time filter](#time-filter) algorithm to translate server timestamps to their local clock for synchronized playback. The time filter is a two-dimensional Kalman filter that tracks both clock offset and drift. The [time-filter](https://github.com/Sendspin/time-filter) repository has a C++ reference implementation.

Each [`server/time`](#server--client-servertime) response provides the four timestamps needed by the filter: the client's transmitted timestamp, the server's received timestamp, the server's transmitted timestamp, and the client's receive time (see [Receive timestamps](#receive-timestamps)). Clients feed these into the [time filter update](#time-filter-update) and use [`compute_client_time`](#time-conversion) to convert server timestamps to local clock values for playback scheduling.

A client MUST NOT send its initial `client/state` until its time filter's `count` is at least 1.

### <a id="time-filter"></a><a id="section-9.1"></a>9.1. Time filter

The time filter estimates `offset`, the server clock minus the client clock, and `drift`, the rate at which `offset` changes. All times are in microseconds, and the filter keeps its state in double-precision floating point.

Each `server/time` response gives one measurement. With `T1` as `client_transmitted`, `T2` as `server_received`, `T3` as `server_transmitted`, and `T4` as the client's receive time for the response (see [Receive timestamps](#receive-timestamps)):

```
measurement = ((T2 - T1) + (T3 - T4)) / 2
max_error   = ((T4 - T1) - (T3 - T2)) / 2
time_added  = T4
```

All four timestamps are integers, and `/ 2` is integer division truncating toward zero. `measurement` is the offset this exchange observed, and `max_error`, half the round-trip delay, is the worst-case error of that offset when the network delays in the two directions differ.

#### <a id="time-filter-parameters"></a><a id="section-9.1.1"></a>9.1.1. Time filter parameters

Clients SHOULD use these parameter values:

| Parameter | Value | Purpose |
|---|---|---|
| `process_std_dev` | 0.0 | Offset random-walk diffusion, in µs per √µs |
| `drift_process_std_dev` | 1e-11 | Drift random-walk diffusion, in 1 per √µs |
| `forget_factor` | 2.0 | Value greater than 1 whose square scales the covariances on a large residual |
| `adaptive_cutoff` | 3.0 | Multiple of `max_error` above which a residual is large |
| `min_samples` | 100 | Value `count` must reach before adaptive forgetting applies |
| `drift_significance_threshold` | 2.0 | Signal-to-noise ratio `drift` must exceed before conversions apply it |
| `max_error_scale` | 0.5 | Scale from `max_error` to the measurement standard deviation |

#### <a id="time-filter-update"></a><a id="section-9.1.2"></a>9.1.2. Time filter update

The filter state is `offset`, `drift`, the offset variance `P_oo`, the offset-drift covariance `P_od`, the drift variance `P_dd`, `last_update`, `count`, and `use_drift`. A new filter starts with `P_oo` at infinity, `use_drift` false, and every other value at 0.

For each measurement:

1. If `time_added <= last_update` or `max_error <= 0`, discard the measurement. Otherwise set `dt = time_added - last_update` and `last_update = time_added`.
2. Set the measurement variance `R = (max_error_scale * max_error)^2`.
3. If `count` is 0, set `offset = measurement`, `P_oo = R`, `drift = 0`, and `count = 1`, and skip the remaining steps.
4. If `count` is 1, set `drift = (measurement - offset) / dt` and `P_dd = (P_oo + R) / dt^2`, then `offset = measurement`, `P_oo = R`, and `count = 2`, and skip the remaining steps.
5. Predict from the current state:
   ```
   offset_p = offset + drift * dt
   P_oo_p   = P_oo + 2 * P_od * dt + P_dd * dt^2 + process_std_dev^2 * dt
   P_od_p   = P_od + P_dd * dt
   P_dd_p   = P_dd + drift_process_std_dev^2 * dt
   ```
6. Set the residual `y = measurement - offset_p`. If `count < min_samples`, increment `count`. Otherwise, if `|y| > adaptive_cutoff * max_error`, multiply `P_oo_p`, `P_od_p`, and `P_dd_p` by `forget_factor^2`.
7. Correct the state:
   ```
   S      = P_oo_p + R
   K_o    = P_oo_p / S
   K_d    = P_od_p / S
   offset = offset_p + K_o * y
   drift  = drift + K_d * y
   P_oo   = P_oo_p - K_o * P_oo_p
   P_od   = P_od_p - K_d * P_oo_p
   P_dd   = P_dd_p - K_d * P_od_p
   ```
8. Set `use_drift` to whether `drift^2 > drift_significance_threshold^2 * P_dd`.

`sqrt(P_oo)` is the standard deviation of the offset estimate in microseconds.

#### <a id="time-conversion"></a><a id="section-9.1.3"></a>9.1.3. Time conversion

With `d` as `drift` when `use_drift` is true and 0 otherwise:

```
compute_server_time(t_client) = t_client + round(offset + d * (t_client - last_update))
compute_client_time(t_server) = round((t_server - offset + d * last_update) / (1 + d))
```

`round` rounds to the nearest integer, with halves rounded away from zero. Apart from rounding, `compute_client_time` is the inverse of `compute_server_time`.

### <a id="transmit-timestamps"></a><a id="section-9.2"></a>9.2. Transmit timestamps

Two things report when the server transmitted a message: the `server_transmitted` field, and the `send_ahead` interval carried in binary audio chunks. The server takes this time as late as its implementation permits, after any application-level queueing or per-client scheduling, immediately before the message is encrypted for transmission. A server MUST NOT stamp a message at the time it is enqueued for later transmission.

Delay accruing after that point - transport send buffering, an earlier fragmented message still in flight, link contention - is not represented in the value and is observed by the client as network delay.

### <a id="receive-timestamps"></a><a id="section-9.3"></a>9.3. Receive timestamps

A receiver's receive time for a message is when the message's last byte arrived at the transport; for a [fragmented](#fragmentation) message, the last byte of its final fragment. This applies to the server's `server_received`, the client's receive time for [`server/time`](#server--client-servertime), and the player's `arrival` for audio chunks. Receivers SHOULD take it as close to that arrival as their transport permits, and MUST NOT take it later than when their WebSocket implementation delivers the WebSocket message carrying that last byte.

## <a id="core-messages"></a><a id="section-10"></a>10. Core messages
This section describes the fundamental messages that establish communication between clients and the server. These messages handle initial handshakes, ongoing clock synchronization, stream lifecycle management, and role-based state updates and commands.

Every client and server MUST implement all messages in this section regardless of their specific roles. Role-specific object details are documented in their respective role sections and need to be implemented only if the client supports that role.

[Pairing](#pairing) messages are REQUIRED for all servers; clients implement the subset matching their advertised pairing methods.

WebSocket preserves message order within each direction, but messages in opposite directions can cross. Clients MUST process `stream/start`, `stream/clear`, and `stream/end` in delivery order, even when discarding role data. Servers MUST likewise process `client-stream/start` and `client-stream/end` in delivery order. The server MUST send `server/command`, `server/state`, and `group/update` messages, together with any earlier `server/activate` it has not yet sent, ahead of any binary role data it has not started transmitting.

### <a id="client--server-clientinit"></a><a id="section-10.1"></a>10.1. Client → Server: `client/init`

First message sent by the client after the WebSocket connection is established. Contains information necessary for conducting the Noise handshake.

- `keys`: object - client's static public keys. The server derives the `client_id` from them, see [Identities](#identities). Persistent across reconnections so servers can associate clients with previous connections (e.g., remembering group membership, settings, playback queue). The server MUST ignore an unrecognized member
  - `x448`: string - X448 public key, 56 bytes base64url-encoded without padding (75 characters)
  - `mlkem1024?`: string - ML-KEM-1024 public key, 1568 bytes base64url-encoded without padding (2091 characters), required if `versions` holds `2`, absent otherwise
- `versions`: integer[] - versions of the core message format that the client implements (independent of role versions), at least one. [Version 1 connections](#version-1-connections) gives the entries a client sends. Servers MUST ignore entries they do not implement
- `cipher`: 'ChaChaPoly' | 'AESGCM' - Noise cipher the client picked for this connection. See [Ciphers](#ciphers)

The server selects the highest entry of `versions` that it implements and returns it as `version` in [`server/init`](#server--client-serverinit). When it implements none, it answers with [`server/error`](#server--client-servererror) reason `'unsupported_version'` (see [Failure handling](#failure-handling)). The selected version is the core version of the connection. A client MUST close the connection on a `server/init` whose `version` is not an entry of the `versions` it sent.

### <a id="server--client-serverinit"></a><a id="section-10.2"></a>10.2. Server → Client: `server/init`

Response to the [`client/init`](#client--server-clientinit) message with corresponding information about the server.

The server sends `server/init` immediately followed by the first [`noise/handshake`](#client--server-noisehandshake) message (Noise message 1) without waiting for any client message in between.

- `keys`: object - server's static public keys. The client derives the `server_id` from them, see [Identities](#identities). The client MUST ignore an unrecognized member
  - `x448`: string - X448 public key, 56 bytes base64url-encoded without padding (75 characters)
  - `mlkem1024?`: string - ML-KEM-1024 public key, 1568 bytes base64url-encoded without padding (2091 characters), required if `version` is `2`, absent otherwise
- `version`: integer - version of the core message format that the connection uses (independent of role versions): the highest entry of the client's `versions` that the server implements

### <a id="client--server-noisehandshake"></a><a id="section-10.3"></a>10.3. Client ↔ Server: `noise/handshake`

Carries one Noise handshake message. Sent twice during the handshake: once by the server (Noise message 1, sent immediately after [`server/init`](#server--client-serverinit)), and once by the client in response (Noise message 2).

- `data`: string - base64url-encoded Noise handshake message bytes (no padding)

The encrypted payload carried inside each Noise handshake message is a UTF-8 JSON object:

- **Noise message 1 payload** (server → client): 
  - `psk_id`: string - 43-character base64url-encoded hash derived from the PSK. Used by the client to select the PSK before processing message 2; the message-1 payload is decryptable without the PSK (see [Pre-shared key](#pre-shared-key))
  - `psk_category`: 'lt' | 'pr' | 'sn' - the category the server is using the referenced PSK as: long-term, pairing, or Sentinel. A `psk_id` the client holds only under a different category is a lookup miss (see [Pre-shared key](#pre-shared-key)). The codes share one length, so the encrypted payload's length is independent of the category
- **Noise message 2 payload** (client → server): the empty object as the literal two bytes `{}` (not a zero-length Noise payload)

A malformed inner handshake payload (not valid UTF-8 JSON of the shape above, including a `psk_category` outside the three defined codes) is a [silent failure](#failure-handling) and closes the WebSocket.

After both handshake messages have been exchanged, both sides switch to Noise transport mode (all subsequent messages travel as the binary messages described above).

The same `noise/handshake` message is used for the in-band [re-handshake](#re-handshake): the two messages then travel as ordinary encrypted JSON messages (binary messages, message type `0`), not bare Noise bytes. Noise message 2 is still encrypted under the pre-re-handshake transport keys; the first binary message each side sends after the handshake completes uses the new keys.

### <a id="server--client-servererror"></a><a id="section-10.4"></a>10.4. Server → Client: `server/error`

Sent by the server in place of [`server/init`](#server--client-serverinit) when it cannot accept the client's [`client/init`](#client--server-clientinit). The server closes the connection after sending. See [Failure handling](#failure-handling).

- `reason`: string - one of:
  - `'unsupported_version'` - the client's `versions` holds no version the server implements
  - `'unsupported_cipher'` - the client's `cipher` is not one the server implements
  - `'malformed'` - `client/init` is not valid JSON of the defined shape

The client MUST close the connection on receiving `server/error`. An unrecognized `reason` is [plain text](#definitions) from an unauthenticated peer: a client that shows or logs it labels it as text the server sent.

### <a id="server--client-serverhello"></a><a id="section-10.5"></a>10.5. Server → Client: `server/hello`

First message sent by the server after the initial Noise handshake completes. Sent once per connection as an encrypted message (binary message, message type `0`).

- `name`: string - friendly name of the server, [plain text](#definitions). MUST be at most 64 bytes in UTF-8
- `languages?`: string[] - list of 1-8 [BCP 47](https://www.rfc-editor.org/info/bcp47) language tags in descending operator preference (e.g., `["ca", "es", "en"]`) - a hint about the languages the operator understands, informing any operator-facing output. Each tag MUST be at most 35 bytes in UTF-8
- `source@v1_support?`: object - required if the server supports the `source@v1` role, absent otherwise ([see server-side source@v1 support object details](#server--client-serverhello-sourcev1-support-object))

### <a id="client--server-clienthello"></a><a id="section-10.6"></a>10.6. Client → Server: `client/hello`

Sent by the client once it has received [`server/hello`](#server--client-serverhello). Sent once per connection as an encrypted message (binary message, message type `0`). Contains information about the client's capabilities and roles.

Clients that can output audio SHOULD have the role `player`.

- `name`: string - friendly name of the client, [plain text](#definitions). MUST be at most 64 bytes in UTF-8. A client can let servers change it with [`'set_name'`](#server--client-servercommand)
- `device_info?`: object - optional information about the device. Each string is [plain text](#definitions) and MUST be at most 64 bytes in UTF-8
  - `product_name?`: string - device model/product name
  - `manufacturer?`: string - device manufacturer name
  - `software_version?`: string - software version of the client (not the Sendspin version)
  - `mac_address?`: string - MAC address of the network interface the connection is opened on, in lowercase colon-separated form (e.g., `aa:bb:cc:dd:ee:ff`)
- `supported_roles`: string[] - versioned roles supported by the client (e.g., `player@v1`, `controller@v1`). Defined versioned roles are:
  - `player@v1` - outputs audio
  - `source@v1` - captures audio from a local input and streams it to the server
  - `controller@v1` - controls the current group
  - `metadata@v1` - displays text metadata describing the currently playing audio
  - `artwork@v1` - displays artwork images
  - `visualizer@v1` - visualizes audio
  - `color@v1` - receives colors derived from the current audio
- `player@v1_support?`: object - required if `player@v1` is listed, absent otherwise ([see player@v1 support object details](#client--server-clienthello-playerv1-support-object))
- `visualizer@v1_support?`: object - required if `visualizer@v1` is listed, absent otherwise ([see visualizer@v1 support object details](#client--server-clienthello-visualizerv1-support-object))
- `supported_pair_methods`: object - pairing methods this client currently offers, keyed by method identifier, each value a [pair-method descriptor](#client--server-clienthello-pair-method-descriptor). Every client offers at least the pairing PSK method (see [Pairing](#pairing))
- `unpaired_access`: object - whether this client currently admits [unpaired access](#unpaired-access)
  - `enabled`: boolean - true if the client currently admits unpaired access

When a role version defines a support object, its key in `client/hello` or `server/hello` is the [role-version identifier](#role-versioning) followed by `_support` (e.g., `player@v1_support`, `player@v2_support`). [Application-specific roles](#application-specific-roles) or role versions follow the same pattern in `client/hello` (e.g., `_myapp_display@v1_support`, `player@_experimental_support`).

If a role version requires a support object, the server MUST NOT activate that version when the object is missing from `client/hello`.

A `client/hello` MUST NOT exceed 16384 bytes of UTF-8 JSON. Servers MUST NOT reject a `client/hello` for its size within this limit and MAY close the connection on one that exceeds it.

### <a id="server--client-serveractivate"></a><a id="section-10.7"></a>10.7. Server → Client: `server/activate`

Declares the server's current purpose on this connection. Sent as an encrypted message (binary message, message type `0`). MAY be re-sent to change the activity set, active roles, or pairing parameters, subject to the activation and pairing rules.

- `activities`: ('playback' | 'pairing')[] - the set of currently-active purposes on this connection. MAY be empty. Members are unordered and unique
- `active_roles?`: string[] - versioned roles that are active for this client (e.g., `player@v1`, `controller@v1`), drawn from the client's `supported_roles`, required on the first `server/activate`. Persists across subsequent `server/activate` messages that omit it. MUST be empty on connections not capable of playback (see below). A client treats a first `server/activate` that omits it as carrying an empty `active_roles`
- `pairing?`: object - parameters of the pairing attempt this activation admits, required if `'pairing'` is in `activities`, absent otherwise. A client ignores this field when `activities` does not include `'pairing'`
  - `method`: 'dynamic_pairing_code' | 'pairing_psk' | 'static_pairing_code' - pairing method the server picked, drawn from the client's `supported_pair_methods`
  - `format?`: 'digits' | 'qr_code' - the dynamic [emission format](#dynamic-pairing-code-flow), drawn from the client's `dynamic_pairing_code` descriptor, required if `method` is `'dynamic_pairing_code'`, absent otherwise. The server selects `'qr_code'` only when its operator interface can scan a QR code

The activity sets the server may legitimately declare are constrained by which PSK matched during the [Noise handshake](#encryption):

| PSK matched | Allowed activity sets |
|---|---|
| [long-term PSK](#definitions) | `[]` or `['playback']` |
| [pairing PSK](#definitions) | `[]`, `['pairing']`, `['playback']`¹, `['playback', 'pairing']`¹ |
| [Sentinel PSK](#pre-shared-key) | `[]`, `['pairing']`, `['playback']`¹, `['playback', 'pairing']`¹ |

¹ Only when the client has [unpaired access](#unpaired-access) enabled.

When `'pairing'` is in `activities`, `pairing.method` MUST be `'pairing_psk'` if and only if the matched PSK is the [pairing PSK](#definitions), and MUST be a method present in the client's [`supported_pair_methods`](#client--server-clienthello).

**Playback-capable connections:** A connection is **playback-capable** when its `activities` extended with `'playback'` are an allowed set for the matched PSK; a connection already declaring `'playback'` is therefore playback-capable exactly when its `activities` are an allowed set. Only a playback-capable connection MAY carry a non-empty `active_roles`, and it MAY do so even when `'playback'` is not currently in `activities`. The client re-evaluates this constraint on every `server/activate` against the persisted `active_roles`: if a later activation changes `activities` so the connection is no longer playback-capable without explicitly sending `active_roles`, the persisted roles are treated as empty rather than the message rejected.

`server/activate` is **admissible** when it satisfies the constraints above. When one is not admissible, the client rejects it, selecting the response by the first rule that applies:

- If the session is [unpaired](#definitions), the client does not have [unpaired access](#unpaired-access) enabled, and enabling unpaired access would make the activation admissible - close the connection with [`client/goodbye`](#client--server-clientgoodbye) reason `'pairing_required'`.
- If `activities` is not an allowed set for the matched PSK, `active_roles` names a role the client did not list in `supported_roles`, or `active_roles` is non-empty on a connection that is not playback-capable - close the connection with [`client/goodbye`](#client--server-clientgoodbye) reason `'unauthorized'`.
- If `'pairing'` is in `activities` with a `pairing.method` the matched PSK disallows or the client does not currently offer, or a `pairing.format` the client does not currently offer - reply with [`pair/abort`](#client--server-pairabort) reason `'method_not_supported'`, leaving the connection open without applying the activation: `activities` and `active_roles` stay as the last applied `server/activate` left them. The rejected `server/activate` still counts toward the [pairing index](#messages). The client still abandons a [pairing attempt](#entering-and-leaving-pairing) that an earlier `server/activate` admitted, started or not.

**Worked example (`'pairing_required'`):** A Sentinel-keyed connection to a client with unpaired access disabled receives `activities: ['playback']` and `active_roles: ['player@v1']`. Under a hypothetical `unpaired_access: enabled`, `['playback']` would be an allowed set for the Sentinel PSK and the connection would be playback-capable, so the activation would be admissible: the client closes with `'pairing_required'`.

Servers SHOULD declare the minimal set of activities that reflects the connection's current purpose, and drop an activity as soon as that purpose ends. Admission between competing connections is decided by the highest-ranked declared activity (see [Multiple servers](#multiple-servers-server-initiated)), so keeping an unused activity declared would degrade multi-server cooperation. A server SHOULD declare `'playback'` while the client's group is playing or while it wants the client's `source` to stream, whatever roles are active, and drop it once neither is the case, not at a track change or while the client moves to another playing group.

Servers normally activate the client's [preferred](#priority-and-activation) version of each role, but MAY omit a role at their discretion (e.g., based on whether the session is paired, deployment context, or operator policy). Checking `active_roles` is therefore required to determine what the client may actually use on this session.

Role removal includes explicit removal from `active_roles`, implicit removal when the connection is no longer playback-capable, and replacement of an active role version.

Before a `server/activate` removes a server-to-client stream role (`player`, `artwork`, `visualizer`, or an application-specific role with such a stream), the server MUST send [`stream/end`](#server--client-streamend) for that role if its stream is active. Before a `server/activate` drops `'playback'` from `activities`, the server MUST send `stream/end` for the `player` and `visualizer` streams if they are active. If the first activation after a [re-handshake](#re-handshake) will remove such a role or drop `'playback'`, the server MUST send any required `stream/end` before starting the re-handshake.

When applying a `server/activate`, the client MUST:

- For every removed server-to-client stream role, stop its remaining output, clear its buffers, and release temporary output effects applied by that role, such as ducking. This applies even if an earlier `stream/end` allowed buffered data to finish playing.
- For every removed role with an open client-to-server stream (`source`, or an application-specific role with such a stream), stop sending its binary data and send [`client-stream/end`](#client--server-client-streamend) for that role.
- For every removed role that defines a [`server/state`](#server--client-serverstate) object (`metadata`, `color`, `controller`, or an application-specific role), immediately discard the current state and any pending scheduled update. No preceding `server/state` is required.

State for roles that remain active at the same version is unchanged.

Servers MUST ignore inactive-role objects in `client/state` and `client/command`, leaving their values unvalidated, without closing solely for their presence, since the client may not yet have received the role removal. Servers MUST discard binary messages whose type is assigned only to inactive roles. Client-level fields and objects for active roles are processed normally.

Clients MUST ignore inactive-role objects in `stream/start`, `server/state`, and `server/command`, leaving their values unvalidated, and MUST discard binary messages whose type is assigned only to inactive roles. Other fields and objects for active roles are processed normally.

### <a id="client--server-clienttime"></a><a id="section-10.8"></a>10.8. Client → Server: `client/time`

Sends current internal clock timestamp (in microseconds) to the server.
Once received, the server responds with a [`server/time`](#server--client-servertime) message containing timing information for the [time filter](#clock-synchronization).

- `client_transmitted`: integer - client's internal clock timestamp in microseconds

### <a id="server--client-servertime"></a><a id="section-10.9"></a>10.9. Server → Client: `server/time`

Response to the [`client/time`](#client--server-clienttime) message with timestamps for the [time filter](#clock-synchronization).

For synchronization, all timing is relative to the server's monotonic clock. These timestamps have microsecond precision and are not necessarily based on epoch time.

- `client_transmitted`: integer - client's internal clock timestamp received in the `client/time` message
- `server_received`: integer - timestamp that the server received the `client/time` message in microseconds
- `server_transmitted`: integer - timestamp that the server transmitted this message in microseconds

### <a id="client--server-clientstate"></a><a id="section-10.10"></a>10.10. Client → Server: `client/state`

The client sends state updates to the server. Contains client-level state and role-specific state objects.

Sent once the client is ready to report its operational status (`available`), and whenever any state changes thereafter. The initial `client/state` is subject to the [clock synchronization](#clock-synchronization) requirements. When a role that defines a state object becomes active in `active_roles`, the client MUST send an update that includes that role's object. The server MUST NOT send that role's binary data until it has received that object. For a role that defines no state object, the client's initial `client/state` opens its binary data instead. On reactivation, such roles use the latest reported `available` without requiring a new `client/state`.

A client whose `active_roles` are non-empty sends the initial `client/state` even when none of its roles defines a state object.

Every message MUST carry `available` and the full state of the `client` object and each role object it includes. Omitting an object leaves its state unchanged.

- `available`: boolean - whether the client is available to participate in Sendspin playback
  - `true` - the client is operational and ready to participate in playback
  - `false` - the client is in use by an external system and will not yield to Sendspin on request. See [External source handling](#external-source-handling)
- `client?`: object - client-level state. A client that supports a client-level command MUST include it in its initial `client/state`; other clients omit it
  - `supported_commands`: string[] - client-level commands the server MAY send in [`server/command`](#server--client-servercommand) on this connection, subset of: `'set_name'`, empty when the client accepts none. Servers MUST ignore entries they do not recognize
  - `name`: string - current friendly name of the client, [plain text](#definitions). MUST be at most 64 bytes in UTF-8
- `player?`: object - only if the `player` role is active ([see player state object details](#client--server-clientstate-player-object))
- `source?`: object - only if the `source` role is active ([see source state object details](#client--server-clientstate-source-object))
- `artwork?`: object - only if the `artwork` role is active ([see artwork state object details](#client--server-clientstate-artwork-object))
- `visualizer?`: object - only if the `visualizer` role is active ([see visualizer state object details](#client--server-clientstate-visualizer-object))

[Application-specific roles](#application-specific-roles) MAY also include objects in this message (keys starting with `_`).

### <a id="external-source-handling"></a><a id="section-10.11"></a>10.11. External source handling

A client can be taken over by a non-Sendspin activity (playing other media, another protocol, an HDMI input, and so on). How it reports this depends on whether it will still yield to Sendspin on request.

Changing local availability does not itself end a server-to-client stream. Clients MUST continue processing `stream/start`, `stream/clear`, and `stream/end` while unavailable, since those messages may have been sent before the server received the availability update.

#### <a id="interruptible-activity-client-stays-available"></a><a id="section-10.11.1"></a>10.11.1. Interruptible activity (client stays available)

If the external activity can be interrupted by Sendspin at any time, the client SHOULD remain `available: true` so the server can take it over.

To stop taking part in its group's playback while performing non-Sendspin activity, a client MAY leave its current group with [`client/leave`](#client--server-clientleave). This is only needed while the group's `playback_state` is `'playing'`: a client in a stopped group keeps its grouping by staying, and later playback may still take it over.

#### <a id="non-interruptible-activity-client-becomes-unavailable"></a><a id="section-10.11.2"></a>10.11.2. Non-interruptible activity (client becomes unavailable)

When a client reports `available: false`, it indicates the client is in use by an external system (e.g., a different audio source, HDMI input, or local media playback) and will not participate in Sendspin playback with this server until it returns to `available: true`.

A client SHOULD report `available: false` only while it will not yield to Sendspin, and SHOULD return to `available: true` as soon as it is again willing to be taken over.

#### <a id="server-behavior-when-a-client-becomes-unavailable-available-false"></a><a id="section-10.11.3"></a>10.11.3. Server behavior when a client becomes unavailable (`available: false`)

A client becomes unavailable when it reports `available: false`, including in its initial `client/state`.

If the client is in a multi-client group:
1. Remember the client's current group as its **previous group** (see [switch command cycle](#switch-command-cycle))
2. Move the client to a new solo group (stopped)
   - Send [`group/update`](#server--client-groupupdate) with the new group information
   - Send [`stream/end`](#server--client-streamend) for all active streams, if any

If the client is already in a solo group:
- Stop playback and send [`stream/end`](#server--client-streamend) for all active streams, if any
- If `playback_state` was not already `'stopped'`, send [`group/update`](#server--client-groupupdate) reporting `playback_state: 'stopped'`

When a client returns to `available: true`, the server MUST NOT auto-rejoin it to its previous group or restart playback. The client remains in the solo group until the server groups it for another reason, such as an explicit [`'switch'`](#switch-command-cycle), an operator action, or a start of playback that includes it.

### <a id="client--server-clientcommand"></a><a id="section-10.12"></a>10.12. Client → Server: `client/command`

The client sends commands to the server. Contains command objects based on the client's active roles.

- `controller?`: object - only if the `controller` role is active ([see controller command object details](#client--server-clientcommand-controller-object))

[Application-specific roles](#application-specific-roles) MAY also include objects in this message (keys starting with `_`).

### <a id="client--server-clientleave"></a><a id="section-10.13"></a>10.13. Client → Server: `client/leave`

Leaves the client's current group. No payload fields.

A client sends this when it no longer wants to take part in its group's playback, for example while performing an [interruptible non-Sendspin activity](#interruptible-activity-client-stays-available).

The server handles it as [when the client becomes unavailable](#server-behavior-when-a-client-becomes-unavailable-available-false): the client ends up in a solo group with playback stopped, and the server then treats it as a client that returned to `available: true`. Unlike becoming unavailable, a leave ends no stream by itself. Each stream continues or ends as it would for any client in the new solo group.

### <a id="server--client-serverstate"></a><a id="section-10.14"></a>10.14. Server → Client: `server/state`

The server sends state updates to the client. Contains role-specific state objects.

Every message MUST carry the full state of each role object it includes. Omitting a role object leaves that role's state unchanged and any pending scheduled update in place. For the `metadata` and `color` objects, a future `timestamp` defers when the state takes effect (see scheduled updates for [`metadata`](#scheduled-metadata-updates) and [`color`](#scheduled-color-updates)).

The server MUST NOT send `server/state` until it receives the initial [`client/state`](#client--server-clientstate), which the client sends only after it has established [clock synchronization](#clock-synchronization). On receiving it, the server MUST promptly send the current state of each active role that defines a `server/state` object. The requirements below to send `server/state` promptly apply only from then on.

After a `server/activate` adds or re-adds a role that defines a `server/state` object, the server MUST promptly send a `server/state` containing that role's current state. The server MUST NOT activate such a role until it can provide a complete state object as defined by that role, and MUST deactivate it if it can no longer do so.

The server MUST promptly report each change to an active role's `server/state` object unless it already sent that change to the client as a scheduled update and has since sent no message that discards or replaces that update. Playback progress advancing as reported requires no new message.

The first `server/state` sent for a role on a connection, and the first after that role is re-added to `active_roles`, MUST carry a past or present `timestamp` if the role object has one, so the client is brought up to date before any scheduled update follows.

- `metadata?`: object - only if the `metadata` role is active ([see metadata state object details](#server--client-serverstate-metadata-object))
- `controller?`: object - only if the `controller` role is active ([see controller state object details](#server--client-serverstate-controller-object))
- `color?`: object - only if the `color` role is active ([see color state object details](#server--client-serverstate-color-object))

[Application-specific roles](#application-specific-roles) MAY also include objects in this message (keys starting with `_`).

### <a id="server--client-servercommand"></a><a id="section-10.15"></a>10.15. Server → Client: `server/command`

The server sends commands to the client. Contains a client-level command object and role-specific command objects.

- `client?`: object - a client-level command
  - `command`: 'set_name' - MUST be listed in `supported_commands` from the latest `client` object the server received in [`client/state`](#client--server-clientstate); commands absent from the client's current `supported_commands` are ignored by the client
  - `name?`: string - new friendly name of the client, [plain text](#definitions), required if `command` is `'set_name'`, absent otherwise. MUST be at most 64 bytes in UTF-8
- `player?`: object - only if the `player` role is active ([see player command object details](#server--client-servercommand-player-object))
- `source?`: object - only if the `source` role is active ([see source command object details](#server--client-servercommand-source-object))

[Application-specific roles](#application-specific-roles) MAY also include objects in this message (keys starting with `_`).

**Name:** `'set_name'` renames the client. The client MUST persist the new name across reboots and server reconnections and report it in `name` on every connection where it sends `client/state`. The latest reported `name` replaces the `name` from [`client/hello`](#client--server-clienthello), and the client uses it from then on in `client/hello`. A server SHOULD send `'set_name'` only when its operator changes the name. A client that holds a [pairing record](#pairing-records) MUST NOT list `'set_name'` on an [unpaired session](#definitions). A client that holds none MAY list it there, until it is paired. The server learns the client-level commands from `client/state`, so it can rename a client only on a connection where it has activated at least one role.

### <a id="server--client-streamstart"></a><a id="section-10.16"></a>10.16. Server → Client: `stream/start`

Starts a stream for one or more roles. If sent for a role that already has an active stream, updates the stream configuration without ending the stream. Each role defines how data received under the previous configuration is handled.

- `server_transmitted`: integer - timestamp that the server transmitted this message in microseconds
- `player?`: object - only if the `player` role is active ([see player object details](#server--client-streamstart-player-object))
- `artwork?`: object - only if the `artwork` role is active ([see artwork object details](#server--client-streamstart-artwork-object))
- `visualizer?`: object - only if the `visualizer` role is active ([see visualizer object details](#server--client-streamstart-visualizer-object))

[Application-specific roles](#application-specific-roles) MAY also include objects in this message (keys starting with `_`).

The server MUST NOT send `stream/start` unless the latest [`client/state`](#client--server-clientstate) it has received reports `available: true`, and MUST NOT include the `player` or `visualizer` object unless `'playback'` is in the connection's `activities`.

On a connection without `'playback'`, the client MUST ignore the `player` and `visualizer` objects in `stream/start`, leaving their values unvalidated, and discard player audio and visualization data.

Each role's stream configuration is derived from what the client reports about itself: the role's support object in [`client/hello`](#client--server-clienthello) for constant capabilities, and the role's [`client/state`](#client--server-clientstate) object for the stream-configuration fields the client may change during the connection (each role may define both). When the server sends a [`server/activate`](#server--client-serveractivate) that adds or re-adds a role that defines a `client/state` object, it MUST wait until it receives a `client/state` containing that role's object before starting that role's stream. When a `client/state` changes a role's stream-configuration fields while a stream is active for that role, the server re-derives the stream configuration and, if it changed, sends a `stream/start` with the new configuration. When no stream is active for the role, the updated state applies to the next stream the server starts for that role.

Clients may change their stream-configuration fields to adapt to changing network conditions, CPU constraints, or display requirements. The server maintains separate encoding for each client, allowing heterogeneous device capabilities within the same group.

### <a id="server--client-streamclear"></a><a id="section-10.17"></a>10.17. Server → Client: `stream/clear`

Clients MUST clear buffers for the specified roles without ending their streams. Used for seek operations and track jumps (switching to a different track without stopping the stream). With `from_timestamp`, it clears only the data from that time on, for example to mix an announcement into the music or to change a next track that was already buffered.

The server MUST NOT send this message when no targeted streams are active.

- `server_transmitted`: integer - timestamp that the server transmitted this message in microseconds
- `from_timestamp?`: integer - server clock time in microseconds. If present, clients keep the buffered data before this time and clear only the data at or after it, as each targeted role defines
- `roles?`: string[] - non-empty list of roles to clear: [`'player'`](#server--client-streamclear-player), [`'visualizer'`](#server--client-streamclear-visualizer), or both. Every listed role MUST have an active stream. If omitted, clears all active player and visualizer streams

[Application-specific roles](#application-specific-roles) MAY also be included in this array (names starting with `_`).

### <a id="server--client-streamend"></a><a id="section-10.18"></a>10.18. Server → Client: `stream/end`

Ends the stream for one or more roles. Each side MUST treat the targeted streams as inactive once it sends or receives this message, even if buffered output continues.

For each specified role, clients MUST stop output and clear its buffers unless that role explicitly defines different completion behavior. In that case, clients MUST follow the role's rules, such as finishing playback of buffered data.

For roles following a media queue, this message is expected to be sent when the group pauses, or when playback is over and the queue is empty. Specifically:

- **Track transitions** (a track ends and the next begins naturally): stream commands SHOULD NOT be sent, except `stream/start` to update the existing stream configuration. The stream continues uninterrupted to support gapless playback and server-inserted crossfade.
- **Seeks** (jumping to a position within the current track): send `stream/clear` instead.
- **Track jumps** (skipping to a different track): treat identically to a seek, sending `stream/clear` instead of `stream/end`. Conceptually, the entire queue is a single continuous stream.

Servers MUST NOT send `stream/end` in these cases because it signals actual playback termination, causing clients to stop output entirely rather than continue playing.

When a group pauses, the server MUST end the active `player` and `visualizer` streams, but not the `artwork` stream, and MUST send a new `stream/start` when playback resumes.

The server MUST NOT send this message when no server-to-client streams are active.

- `roles?`: string[] - non-empty list of roles to end streams for (`'player'`, `'artwork'`, `'visualizer'`). Every listed role MUST have an active stream. If omitted, ends all active streams

[Application-specific roles](#application-specific-roles) MAY also be included in this array (names starting with `_`).

### <a id="client--server-client-streamstart"></a><a id="section-10.19"></a>10.19. Client → Server: `client-stream/start`

Starts a client-to-server stream for one or more roles. If sent for a role whose stream is open, updates the stream configuration without ending the stream.

- `source?`: object - only if the `source` role is active ([see source object details](#client--server-client-streamstart-source-object))

[Application-specific roles](#application-specific-roles) MAY also include objects in this message (keys starting with `_`).

### <a id="client--server-client-streamend"></a><a id="section-10.20"></a>10.20. Client → Server: `client-stream/end`

Ends the client-to-server stream for one or more roles.

- `roles?`: string[] - non-empty list of roles to end streams for ([`'source'`](#client--server-client-streamend-source)). If omitted, ends all open client-to-server streams

[Application-specific roles](#application-specific-roles) MAY also be included in this array (names starting with `_`).

### <a id="server--client-groupupdate"></a><a id="section-10.21"></a>10.21. Server → Client: `group/update`

State update of the group this client is part of.

The server MUST promptly send this message after the first `server/activate` on a connection and whenever any field listed below changes.

Every message MUST carry all fields listed below.

- `playback_state`: 'playing' | 'stopped' - playback state of the group. A paused group reports `'stopped'`
- `group_id`: string - identifier of the group this client is part of: 32 bytes chosen by the server, base64url-encoded without padding (43 characters). A value that is not 43 base64url characters is a protocol error: the client MUST close the connection. The identifier MUST NOT change while the group exists, but MAY change after a server restart
- `group_name`: string - friendly name of the group, [plain text](#definitions). MUST be at most 64 bytes in UTF-8

### <a id="server--client-serverunpair"></a><a id="section-10.22"></a>10.22. Server → Client: `server/unpair`

Sent by a paired server to drop its own pairing record from the client. Valid regardless of the current `activities`, subject to the [initial message sequence](#communication) and [re-handshake restrictions](#re-handshake). No payload fields.

The server also removes its corresponding pairing record.

**Client behavior:**

- Remove the matched pairing record, send [`client/goodbye`](#client--server-clientgoodbye) reason `'unpaired'`, and close the connection.
- If the session is [unpaired](#definitions), ignore the message and continue unchanged.

### <a id="client--server-clientgoodbye"></a><a id="section-10.23"></a>10.23. Client → Server: `client/goodbye`

Sent by the client before gracefully closing the connection. This allows the client to inform the server why it is disconnecting.

Upon receiving this message, the server SHOULD initiate the disconnect.

- `reason`: 'another_server' | 'shutdown' | 'restart' | 'user_request' | 'unauthorized' | 'pairing_required' | 'concurrent_attempt' | 'unpaired'
  - `'another_server'` - the client is switching to a different server. A client that leaves one server for another MUST send this reason to the server it is leaving. The server SHOULD NOT auto-reconnect but SHOULD show the client as available for future playback
  - `'shutdown'` - the client is shutting down. When the device is powering off or otherwise going offline and no more specific reason applies, clients SHOULD send this reason. The server SHOULD auto-reconnect
  - `'restart'` - the client is restarting and will reconnect. The server SHOULD auto-reconnect
  - `'user_request'` - operator explicitly requested to disconnect from this server. The server SHOULD NOT auto-reconnect
  - `'unauthorized'` - the server declared an activity set or `active_roles` the client is not authorized for (see [`server/activate`](#server--client-serveractivate)). The server SHOULD NOT auto-reconnect with the same activity set
  - `'pairing_required'` - the client refused, or no longer admits, an [unpaired access](#unpaired-access) connection because it does not have unpaired access enabled. The server SHOULD NOT auto-reconnect without pairing first
  - `'concurrent_attempt'` - the client refused the connection under the [multiple-server admission rules](#multiple-servers-server-initiated). The server MAY retry later
  - `'unpaired'` - the client has processed [`server/unpair`](#server--client-serverunpair) from this server. The server SHOULD NOT auto-reconnect

For an unrecognized `reason`, the server SHOULD NOT auto-reconnect.

An auto-reconnect is any new connection made without an operator action, including one prompted by an mDNS response for the client, whether it reports a new service or updates a known one.

Once the client has [admitted](#multiple-servers-server-initiated) a newer connection from the same server, how an older one ends has no effect on auto-reconnects.

While the client's mDNS service is removed, servers SHOULD stop retrying an auto-reconnect and wait for an mDNS response to report the client again.

On a client-initiated connection the server cannot reconnect; the reconnect guidance then applies to the client re-establishing the connection.

Connections may be lost without this message (e.g., crash, network loss). Clients MAY deliberately close without sending `client/goodbye` unless this specification requires it. After sending `client/goodbye`, clients MAY close immediately without waiting for the server to disconnect. When a client disconnects without sending `client/goodbye`:

- On a connection whose `activities` are empty, or include `'playback'`, servers SHOULD assume the disconnect reason is `'restart'` and attempt to auto-reconnect.
- Otherwise, servers SHOULD treat the drop as a session termination and not auto-reconnect; resumption, if desired, is operator-driven.
- Servers SHOULD also apply backoff on repeated Noise-handshake failures to avoid tight reconnect loops.

## <a id="pairing"></a><a id="section-11"></a>11. Pairing

Pairing is the one-time setup that mutually authenticates a client and a server. The pairing flow uses the same WebSocket endpoint and [Noise handshake](#encryption) as every other connection; only the PSK fed into the handshake and the client's post-handshake routing differ (see [Pre-shared key](#pre-shared-key)). After any successful pairing both sides persist the new pairing record, then the server initiates an in-band [re-handshake](#re-handshake) to the newly delivered `long_term_psk`, promoting the channel to a paired session without closing the WebSocket.

This specification defines three pairing methods. Servers MUST implement all three; clients MUST implement the pairing PSK method and MAY implement additionally other methods.

### <a id="methods"></a><a id="section-11.1"></a>11.1. Methods

1. **Pairing PSK** - pairing authenticated by a [pairing PSK](#definitions); no PAKE round, no pairing code. See [Pairing PSK flow](#pairing-psk-flow).
2. **Dynamic pairing code** - pairing with a per-session [pairing code](#definitions) that the client derives from a commit-and-reveal binding to the Noise handshake and emits via an out-channel (display, speaker, etc.) for the operator to enter into the server. See [Dynamic pairing code flow](#dynamic-pairing-code-flow).
3. **Static pairing code** - pairing with a fixed [pairing code](#definitions). Appropriate for devices with no out-channel; vulnerable to MITM if the pairing code is disclosed. See [Static pairing code flow](#static-pairing-code-flow).

A code-based pairing runs over a Sentinel-keyed connection: the channel is unauthenticated until a [PAKE](#pake) round completes. The round establishes trust from scratch and produces a new [long-term PSK](#definitions).

The client reveals the new long-term PSK only after `server_kc` verifies, and only as `wrapped_psk` [sealed under the PAKE key](#wrapping): a peer that cannot complete the PAKE - wrong pairing code, or a man in the middle relaying between two handshakes, whose differing `h` gives each leg a different `sid` - neither triggers the reveal nor can unwrap it.

Static pairing methods (pairing PSK, static pairing code) do not use the device's out-channel. Dynamic pairing (dynamic pairing code) takes over the out-channel - typically the audio output or display - to emit the per-session pairing code.

Clients with a usable out-channel (display, speaker, etc.) SHOULD offer `dynamic_pairing_code` rather than `static_pairing_code`, which is intended for devices without one. Clients with an out-channel able to render a QR code should also offer the `'qr_code'` [emission format](#dynamic-pairing-code-flow).

### <a id="pairing-records"></a><a id="section-11.2"></a>11.2. Pairing records

Each successful pairing produces a pairing record: the new [long-term PSK](#definitions) persisted together with the server's `server_id`. The client MUST persist the new record, replacing any record it already holds for the server.

The server persists the long-term PSK together with the client's `client_id`.

A client MUST be able to store at least 5 pairing records; more is allowed. When a pairing completes at capacity, the client MUST evict an existing record so that the new record persists - a pairing never fails for lack of record storage. Which record is evicted is implementation-defined (for example, the least recently used), except that the client MUST NOT evict a record backing a currently-open connection, provisional or admitted; the client MUST cap its concurrently open paired connections below its record capacity (see [Multiple servers](#multiple-servers-server-initiated)) so an evictable record always exists.

Eviction needs no wire signal. An evicted server's next handshake references a `psk_id` the client no longer holds and lands in the [Sentinel fallback](#sentinel-fallback): the server receives an authenticated credential-mismatch signal and can offer its operator re-pairing.

### <a id="entering-and-leaving-pairing"></a><a id="section-11.3"></a>11.3. Entering and leaving pairing

Pairing can run alongside playback. A [`server/activate`](#server--client-serveractivate) that adds `'pairing'` to `activities` does not by itself affect `active_roles`, streams, or group membership. Where a [pairing window](#pairing-window) holds server-driven output - the speaker playing the stream, the display showing artwork - the client suspends it locally, staying [`available`](#client--server-clientstate) throughout. Streams stay open and their timeline is unaffected: a player discards the audio scheduled during the hold and afterwards resumes in sync.

Each pairing `server/activate` admits one **pairing attempt**, in progress from [`client/pair-init`](#client--server-clientpair-init) until success or [`pair/abort`](#client--server-pairabort). [`client/pair-pending`](#client--server-clientpair-pending) precedes an attempt and does not start it. The client bounds each attempt with an **attempt timeout** measured from its first message (recommended 2 minutes); on expiry it sends `pair/abort` with reason `'attempt_timeout'`.

The `server/activate` that ends the pairing transition declares the connection's resulting `activities` and `active_roles`.

The same `server/activate` can also end a pairing attempt without finalizing: sent in place of [`server/pair-finalize`](#server--client-serverpair-finalize), it persists nothing and discards any received PSK. A client that, after sending [`client/pair-finalize`](#client--server-clientpair-finalize), receives `server/activate` likewise persists nothing.

After sending `pair/abort` or another pairing `server/activate`, or leaving pairing, a server silently discards pairing messages still in flight from the client - messages sent before the client observed the abort or the `server/activate`. A client that has aborted an attempt likewise silently discards pairing messages received before the next `server/activate`. A server also silently discards pairing messages received during a [re-handshake](#re-handshake).

A server MAY send such a cancelling `server/activate` at any point during a pairing attempt. On receipt the client abandons the attempt, discarding all pairing state, and proceeds under the declared activities. A server cancelling on operator action SHOULD first send [`pair/abort`](#client--server-pairabort) with reason `'user_cancelled'`, so the client can surface why the attempt ended. Servers SHOULD apply their own timeout while waiting for [`client/pair-init`](#client--server-clientpair-init), cancelling as above on expiry.

### <a id="unpaired-access"></a><a id="section-11.4"></a>11.4. Unpaired access

A client MAY admit a server with no pairing record to activate roles or declare the `'playback'` activity. The session is [unpaired](#definitions). Whether a client admits unpaired access is governed by its `unpaired_access` setting: the default is the manufacturer's choice, changing it is a local client action (manufacturer-defined), and the current value is advertised in [`client/hello`](#client--server-clienthello) as `unpaired_access.enabled`. A client that stops admitting unpaired access closes any connection relying on it with [`client/goodbye`](#client--server-clientgoodbye) reason `'pairing_required'`.

When unpaired access is enabled, the client MAY send [`client/goodbye`](#client--server-clientgoodbye) with reason `'restart'` and close an existing unpaired connection so the next `client/hello` advertises the updated setting.

On the server side, unpaired access is gated by **operator approval**, granted per [`client_id`](#definitions): a server MUST NOT declare `'playback'` or activate roles on an [unpaired](#definitions) connection to a client its operator has not approved. The operator grants approval through a dedicated approval control. A server MAY also take an operator action that clearly means to use the client, such as starting playback on it, as implied approval. Approval SHOULD persist, MUST be revocable by the operator, and MUST be discarded on a successful pairing. There is no wire flag on the server's side: it extends unpaired access simply by activating roles or declaring `'playback'` in [`server/activate`](#server--client-serveractivate). The server MAY hold the connection at empty `activities`, ready to activate roles once approved, or to enter pairing.

While a client is unapproved, the server SHOULD identify and present it to the operator, including a client that rejected the server's connection under the [multiple-server rules](#multiple-servers-server-initiated). When presenting clients, a server MUST clearly distinguish those that are neither paired nor approved from those that are, so a new client claiming a familiar name cannot pass for an existing device. When an unapproved client offers pairing, the server MUST present it as a clearly available action for that client. For an approved client, pairing SHOULD stay available as an upgrade.

**Security:** Unpaired connections are vulnerable to **man-in-the-middle attacks**. The Sentinel PSK is a published constant, and in the unpaired case neither peer's static key is bound to a known device by any authenticated out-of-band exchange; an attacker on the local network may therefore impersonate either side. The Noise handshake still provides confidentiality and replay protection for the session itself, but offers no assurance about which peer it was established with.

### <a id="pairing-psk-flow"></a><a id="section-11.5"></a>11.5. Pairing PSK flow

The Noise handshake completes using the pairing PSK, authenticating both sides. After the pairing `server/activate`, the client MUST send [`client/pair-init`](#client--server-clientpair-init) followed immediately by [`client/pair-finalize`](#client--server-clientpair-finalize), without waiting for a server response.

**Lifecycle:** The client's pairing PSK MUST be drawn from a [CSPRNG](#definitions) per device and MUST NOT be a fixed default shared across devices, whether provisioned at manufacture or generated by the client. It persists across reboots and is per-client and long-lived: a successful pairing does not consume it (pairing produces a separate [long-term PSK](#definitions)), so it can pair the client with any number of servers. The [pairing token](#pairing-token) is therefore a credential: anyone holding it can pair any server with the client at any time.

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

If a connection is already open under any other PSK - Sentinel or a [long-term PSK](#definitions) - when the operator picks `'pairing_psk'`, the server first [re-handshakes](#re-handshake) to the pairing PSK before sending the `server/activate` shown above.

Two standing client obligations follow from this flow:

1. The client MUST keep its pairing PSK among its handshake PSK candidates at all times, not only while a pairing activity is running: the server's re-handshake to the pairing PSK succeeds only if the client already recognizes its `psk_id`.
2. Before sending [`client/pair-init`](#client--server-clientpair-init), the client MUST verify that the connection's matched PSK is the pairing PSK (the receiving side of the `pairing.method` invariant in [`server/activate`](#server--client-serveractivate)); on mismatch it aborts with [`pair/abort`](#client--server-pairabort) reason `'method_not_supported'`.

**Pairing token:** A server needs both the [pairing PSK](#definitions) and the client's `client_id` to select and verify the client's Noise identity. The two are distributed together in a version-0 [pairing token](#pairing-token):

```
payload = client_id (32 bytes) || pairing_psk (32 bytes) || id_version (1 byte)
```

- `client_id` - the raw 32 bytes whose base64url form is the [`client_id`](#identities).
- `pairing_psk` - the raw 32-byte [pairing PSK](#definitions).
- `id_version` - the version of the [derivation](#identities) of `client_id`, the number in its `"sendspin-id-v2"` label. MUST be `2`, or `1` as [Version 1 connections](#version-1-connections) defines

The operator enters the token into the server to begin the flow. The pairing PSK MUST be exposed as the token, not the bare PSK. The server MUST reject a token with an `id_version` other than `1` or `2`. Before pairing, it MUST confirm the decoded `client_id` matches the one derived from the connection's [`client/init`](#client--server-clientinit).

The reference vector for `client_id = 0x00 0x01 … 0x1f`, `pairing_psk = 0xe0 0xe1 … 0xff` and `id_version = 0x02`:

```
SP:0AAAQEAYEAUDAOCAJBIFQYDIOB4IBCEQTCQKRMFYYDENBWHA5DYP6BYPC4PSOLZXH5DU6V97M5XXO74HR6LZ7J5PW674PT6X37T6757YC
```

### <a id="dynamic-pairing-code-flow"></a><a id="section-11.6"></a>11.6. Dynamic pairing code flow

Pairing with a per-session pairing code derived from the Noise handshake and emitted by the client via its out-channel, in one of two **emission formats** (the activation's [`format`](#server--client-serveractivate)): `'digits'` - a decimal code the operator types into the server - or `'qr_code'` - a code rendered as a QR code that the operator scans into the server. Either way, a [PAKE](#pake) round authenticates both sides. Every attempt is gesture-gated by a [pairing window](#pairing-window).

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

- `nonce_A` - 32 bytes drawn from a [CSPRNG](#definitions) by the server, sent in the first round's [`server/pair-init`](#server--client-serverpair-init), base64url-encoded (43 characters).
- `nonce_B` - 32 bytes drawn from a [CSPRNG](#definitions) by the client, kept private until [`client/pair-confirm`](#client--server-clientpair-confirm) reveals it as `wrapped_nonce_B`, [sealed under the PAKE key](#wrapping).
- `commit_B` - `SHA-512("sendspin-pair-commit-v1" || nonce_B)`, sent by the client in [`client/pair-init`](#client--server-clientpair-init) before any value from the server is known (64 bytes base64url-encoded, 86 characters). Locks the client's contribution to the pairing code derivation.

**Pairing code derivation:** Both formats derive the pairing code from the same digest of the Noise handshake hash `h` and the two nonces:

```
digest   = SHA-512("sendspin-pairing-code-derive-v1" || h || nonce_A || nonce_B)[0..31]

digits:   code_int = uint256_be(digest) mod 10^6
          code     = decimal(code_int) zero-padded to 6 digits
qr_code:  code     = digest[0..23]
```

The hash input is the UTF-8 bytes of the literal label `"sendspin-pairing-code-derive-v1"` (no separator, no NUL terminator) followed by `h` (64 bytes, raw), `nonce_A` (32 bytes, raw), and `nonce_B` (32 bytes, raw); the digest is the first 32 bytes of the SHA-512 output. In the `'digits'` format the 32-byte digest is interpreted as an unsigned big-endian 256-bit integer and reduced modulo 10^6, zero-padded on the left to exactly 6 ASCII digits. The pairing code bytes fed into the [PAKE](#pake) as `PRS` are these 6 ASCII digits - the same per-digit encoding as the static pairing code. In the `'qr_code'` format the pairing code is binary - the first 24 bytes of the digest - and the code bytes fed into the [PAKE](#pake) as `PRS` are these 24 raw bytes.

**Digits emission:** A client that displays the pairing code follows [Pairing code presentation](#pairing-code-presentation). A client that speaks it does so from audio it bundles itself - recordings or a synthesizer - and the server supplies none. A speaking client SHOULD use the best-matching language it supports, treating the server's [`languages`](#server--client-serverhello) as the language priority list under [RFC 4647](https://www.rfc-editor.org/rfc/rfc4647#section-3.4) Lookup matching, and falling back to its own default when nothing matches. Spoken emission reads single digits in the [presentation groups](#pairing-code-presentation) and SHOULD leave a short gap between digits and a longer one between groups.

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

#### <a id="rounds"></a><a id="section-11.6.1"></a>11.6.1. Rounds

An attempt runs **rounds** against the same pairing code. A round begins with [`server/pair-init`](#server--client-serverpair-init) and ends with the client's verification of `server_kc` from [`server/pair-confirm`](#server--client-serverpair-confirm), or with the attempt. Within it the client emits the code, the operator enters it, and a separate PAKE run - fresh secrets, its own `sid` - follows. On a verified `server_kc` the client continues with [`client/pair-confirm`](#client--server-clientpair-confirm). On failure the client either sends [`client/pair-retry`](#client--server-clientpair-retry), asking for another round, or ends the attempt with [`pair/abort`](#client--server-pairabort) reason `'pairing_code_mismatch'`. The client SHOULD retry, and MUST abort instead at the round limit. A retry keeps the attempt, its pairing code, and its running [attempt timeout](#entering-and-leaving-pairing) in place; the server begins the next round with a new `server/pair-init`.

Once a [pairing window](#pairing-window) has counted 20 rounds - the **round limit** - the client MUST abort rather than retry; the window is [exhausted](#pairing-window) and further attempts wait for a new one. A client MAY apply a lower limit, and MAY likewise abort rather than retry short of it.

The limit is not an error state - the method stays offered - and while it holds an attempt back the client sends [`client/pair-pending`](#client--server-clientpair-pending), optionally saying in `message` what it waits for.

The server MUST NOT send [`server/pair-auth`](#server--client-serverpair-auth) in a round until the operator has entered the pairing code in that round. After 20 rounds in an attempt the server MUST NOT begin another, and answers [`client/pair-retry`](#client--server-clientpair-retry) with [`pair/abort`](#client--server-pairabort) reason `'pairing_code_mismatch'`.

### <a id="static-pairing-code-flow"></a><a id="section-11.7"></a>11.7. Static pairing code flow

Pairing with a fixed pairing code. The operator types it into the server, where a [PAKE](#pake) round authenticates both sides. Every attempt is gesture-gated by a [pairing window](#pairing-window).

**Lifecycle:** The static pairing code is a fixed 8-digit value. A factory-provisioned pairing code MUST be drawn uniformly at random from a [CSPRNG](#definitions) per device and MUST NOT be a fixed default shared across devices; a shared default would let anyone pair with any such device.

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

### <a id="pairing-window"></a><a id="section-11.8"></a>11.8. Pairing window

A **pairing window** is a state in which the client has decided to accept pairing attempts. The window admits attempts only on the connection that carries its first, and closes on a completed pairing, cancellation by an operator gesture on the client, window-lifetime expiry, or a new opening gesture.

The window counts a static pairing code attempt when the client receives [`server/pair-auth`](#server--client-serverpair-auth), and a dynamic pairing code [round](#rounds) when it begins. It is exhausted once it has counted five static pairing code attempts, or at the [round limit](#rounds) in the dynamic pairing code flow: it stays open but admits no further attempts.

Drop of its connection frees an unexhausted window for another connection's first attempt. The window keeps its count of attempts and rounds.

An attempt is **gesture-gated** - the client withholds [`client/pair-init`](#client--server-clientpair-init) until a window is open - for every `'static_pairing_code'` and `'dynamic_pairing_code'` attempt.

**Pairing window mechanics:**

- **Opening the window:** An operator gesture on the client - a physical button press, a reset-pinhole press, a button combo, a specific power-cycle pattern, a shake or motion gesture, an action taken through a surface no server can drive, or any equivalent implementation-defined action. Gestures SHOULD be deliberate and hard to induce remotely.
- **Window lifetime:** From window opening, without pausing during attempts. Recommended 5 minutes. On expiry, the window closes silently. An attempt already in progress runs to its own end, but starting another requires a new pairing window.
- **Signal to the server:** The client sends [`client/pair-init`](#client--server-clientpair-init) once the window is open and the [`server/activate`](#server--client-serveractivate) has arrived; while a gesture is awaited it signals [`client/pair-pending`](#client--server-clientpair-pending), optionally naming the gesture in `message`. The server MUST NOT send [`server/pair-auth`](#server--client-serverpair-auth) or [`server/pair-init`](#server--client-serverpair-init) until it has received `client/pair-init`.
- **Out-channel hold:** A client that offers `dynamic_pairing_code` MUST suspend all server-driven output, not only on the emitting out-channel, while a window is open or an attempt it gates is in progress, emitting nothing but pairing state: the code during a dynamic attempt, otherwise its pairing state, such as that it is waiting (see [Forged emission](#dynamic-pairing-code-flow)).

### <a id="pairing-code-presentation"></a><a id="section-11.9"></a>11.9. Pairing code presentation

Grouping is presentation-only: the pairing code value is the contiguous digits, and separators never enter derivation, entry, or `PRS`. The 6-digit dynamic pairing code SHOULD be presented grouped `3-3`, the 8-digit static pairing code `4-4`, with a hyphen between groups (`123-456`, `1234-5678`). Servers SHOULD present matching grouped entry that makes the expected length evident (e.g., one slot per digit) and SHOULD strip separator characters (spaces, hyphens) from typed input.

### <a id="pairing-token"></a><a id="section-11.10"></a>11.10. Pairing token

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

### <a id="pake"></a><a id="section-11.11"></a>11.11. PAKE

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
- `sid` - the UTF-8 bytes `"sendspin-pair-pake-v1"` || `h` || `pairing_index` || `round`. `h` is the Noise handshake hash (64 bytes, raw) available immediately after Noise transport mode begins; `pairing_index` is the number of pairing [`server/activate`](#server--client-serveractivate) messages sent since the last Noise handshake, encoded as a big-endian uint32 (4 bytes); `round` is the number of the [round](#rounds) within the attempt, 1 for the first - always 1 in the static pairing code flow - encoded as a big-endian uint32 (4 bytes).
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

### <a id="wrapping"></a><a id="section-11.12"></a>11.12. Wrapping

In the code-based flows, two values cross the wire only sealed under the PAKE key: the new long-term PSK, carried as `wrapped_psk` in [`client/pair-finalize`](#client--server-clientpair-finalize), and - in the dynamic pairing code flow - the commitment opening `nonce_B`, carried as `wrapped_nonce_B` in [`client/pair-confirm`](#client--server-clientpair-confirm). Both sides derive a key per field:

```
K_wrap = SHA-512(label || sid || PAKE key)[0..31]
```

with `label` `"sendspin-pair-psk-wrap-v1"` for `wrapped_psk` and `"sendspin-pair-nonce-wrap-v1"` for `wrapped_nonce_B`. The hash input is the UTF-8 bytes of the literal label (no separator, no NUL terminator) followed by `sid` (the session id defined in [PAKE](#pake), raw) and the [PAKE key](#pake) (raw); `K_wrap` is the first 32 bytes of the output. To wrap, the client encrypts the 32-byte value with the AEAD of the connection's negotiated [cipher](#ciphers), key `K_wrap`, a 12-byte all-zero nonce, and empty associated data; the field carries the 48-byte ciphertext-plus-tag, base64url-encoded without padding (64 characters). To unwrap, the server decrypts with the same AEAD, key, and nonce, recovering the 32-byte value.

### <a id="protocol-errors"></a><a id="section-11.13"></a>11.13. Protocol errors

A condition during pairing that no conformant peer produces - a malformed or missing field, a PAKE message with the wrong length, a CPace share encoding a low-order point, a revealed nonce that does not match its commitment, an entered code that fails the binding check, a `wrapped_nonce_B` or `wrapped_psk` that fails to decrypt, a delivered long-term PSK equal to the Sentinel PSK or to the pairing PSK the connection is keyed by - is a **protocol error**: the detecting side closes the WebSocket without sending any application-level error message, and persists nothing.

### <a id="client--server-clienthello-pair-method-descriptor"></a><a id="section-11.14"></a>11.14. Client → Server: `client/hello` pair-method descriptor

`supported_pair_methods` in [`client/hello`](#client--server-clienthello) is an object keyed by pairing method identifier. Each value is a descriptor object that advertises the kind of operator interaction the client expects so the server can render appropriate UX.

- `pairing_psk`: object
  - `locations?`: ('device' | 'leaflet' | 'operator')[]
- `static_pairing_code?`: object
  - `locations`: ('device' | 'leaflet' | 'operator')[]
- `dynamic_pairing_code?`: object
  - `out_channels`: ('display' | 'speaker' | 'app')[] - the channels through which the per-session pairing code is conveyed to the operator: the client's display, its speaker, or an external application. Empty if it is conveyed only through channels not listed here
  - `formats`: ('digits' | 'qr_code')[] - the [emission formats](#dynamic-pairing-code-flow) the client offers. Non-empty; `'qr_code'` requires an out-channel able to render a QR code

`locations` lists where the operator can find the method's configured secret: printed on the device, on a leaflet in the box, or set by the operator. An empty `locations` means the operator can find the secret somewhere not listed here. On `pairing_psk`, an absent `locations` means the [pairing token](#pairing-token) is not exposed to the operator and reaches a server without the operator's involvement: the server SHOULD NOT ask the operator for it. A printed pairing PSK MUST be rendered as a QR code of its pairing token.

A server MUST ignore a key it does not recognize - leaving its value unvalidated - and select only among the rest. It MUST likewise ignore unrecognized `formats`, `out_channels`, and `locations` values, treating a `dynamic_pairing_code` left with no recognized format as an unrecognized key, and an `out_channels` or `locations` left with no recognized value as empty. Identifiers not defined here are reserved for future revisions of this specification. As with [unimplemented roles](#detecting-outdated-servers), servers SHOULD track ignored identifiers: they indicate the client speaks a newer revision than the server.

### <a id="messages"></a><a id="section-11.15"></a>11.15. Messages

The pairing messages below are listed in the order they appear in the dynamic pairing code flow (the most complete sequence). The static pairing code flow omits the [`server/pair-init`](#server--client-serverpair-init) and [`client/pair-retry`](#client--server-clientpair-retry) messages and the `commit_B` / `wrapped_nonce_B` fields; the pairing PSK flow additionally omits all `pair-pending`, `pair-auth`, and `pair-confirm` messages.

**Sequence violations:** A pairing message that is out of sequence for the selected method and current state - and not covered by the silent-discard rules in [Entering and leaving pairing](#entering-and-leaving-pairing) - is a [protocol error](#protocol-errors).

**Pairing index:** [`client/pair-pending`](#client--server-clientpair-pending), [`client/pair-init`](#client--server-clientpair-init), and a [`pair/abort`](#client--server-pairabort) from the client carry a `pairing_index` - the number of pairing [`server/activate`](#server--client-serveractivate) messages received since the last Noise handshake. A value lower than the server's own count is a leftover from a superseded pairing and is discarded silently; a higher value is a [protocol error](#protocol-errors).

#### <a id="client--server-clientpair-pending"></a><a id="section-11.15.1"></a>11.15.1. Client → Server: `client/pair-pending`

Reports that the client is holding back the selected attempt: no [pairing window](#pairing-window) is open, or the open one is exhausted. Sent immediately on receiving such a pairing [`server/activate`](#server--client-serveractivate); [`client/pair-init`](#client--server-clientpair-init) follows once the client is ready. Does not start the [attempt](#entering-and-leaving-pairing) or its timeout. The server SHOULD surface the pending state and any `message` to the operator and apply its own timeout (see [Entering and leaving pairing](#entering-and-leaving-pairing)).

- `pairing_index`: integer - see [Pairing index](#messages)
- `message?`: string - a short [plain text](#definitions) sentence for the operator, such as what to do to proceed, preferably in one of the server's [`languages`](#server--client-serverhello). MUST be at most 200 bytes in UTF-8. It comes from an unauthenticated peer: the server shows it attributed to the device

#### <a id="client--server-clientpair-init"></a><a id="section-11.15.2"></a>11.15.2. Client → Server: `client/pair-init`

Starts the pairing [attempt](#entering-and-leaving-pairing). Sent once the pairing [`server/activate`](#server--client-serveractivate) has arrived and the client is not [holding the attempt back](#client--server-clientpair-pending). The server MUST NOT send [`server/pair-auth`](#server--client-serverpair-auth) (static pairing code) or [`server/pair-init`](#server--client-serverpair-init) (dynamic pairing code) before receiving this message.

- `pairing_index`: integer - see [Pairing index](#messages); only a match starts the attempt
- `commit_B?`: string - `SHA-512("sendspin-pair-commit-v1" || nonce_B)` (64 bytes base64url-encoded, 86 characters), required in the [dynamic pairing code flow](#dynamic-pairing-code-flow), absent otherwise

#### <a id="server--client-serverpair-init"></a><a id="section-11.15.3"></a>11.15.3. Server → Client: `server/pair-init`

Begins a [round](#rounds) in the [dynamic pairing code flow](#dynamic-pairing-code-flow). In the first round it answers [`client/pair-init`](#client--server-clientpair-init) and carries the server's nonce; after [`client/pair-retry`](#client--server-clientpair-retry) it is sent without one.

- `nonce_A?`: string - 32 bytes drawn from a [CSPRNG](#definitions), base64url-encoded (43 characters), required in the first round, absent otherwise. See [Dynamic pairing code flow](#dynamic-pairing-code-flow)

On the first round's message the client derives the pairing code. On each receipt it emits the code; the operator then types or scans it into the server.

#### <a id="server--client-serverpair-auth"></a><a id="section-11.15.4"></a>11.15.4. Server → Client: `server/pair-auth`

Server's first PAKE message. Sent once the server has both received [`client/pair-init`](#client--server-clientpair-init) and obtained the pairing code from the operator. In the static pairing code flow the pairing code is available to the operator from the start; in the dynamic pairing code flow the client emits it after [`server/pair-init`](#server--client-serverpair-init).

- `pake_msg_1`: string - server's `init_msg` (56 bytes base64url-encoded, 75 characters). See [PAKE](#pake)

#### <a id="client--server-clientpair-auth"></a><a id="section-11.15.5"></a>11.15.5. Client → Server: `client/pair-auth`

Client's PAKE message, sent in response to [`server/pair-auth`](#server--client-serverpair-auth).

- `pake_msg_2`: string - client's `resp_msg` (1716 bytes base64url-encoded, 2288 characters). See [PAKE](#pake)

#### <a id="server--client-serverpair-confirm"></a><a id="section-11.15.6"></a>11.15.6. Server → Client: `server/pair-confirm`

Server's last PAKE message and confirmation tag, sent after the server has derived the PAKE key from `pake_msg_2`.

- `pake_msg_3`: string - server's `msg3` (1600 bytes base64url-encoded, 2134 characters). See [PAKE](#pake)
- `server_kc`: string - server's confirmation tag (64 bytes base64url-encoded, 86 characters). See [PAKE](#pake)

On receipt, the client verifies `server_kc` before sending [`client/pair-confirm`](#client--server-clientpair-confirm); see [Dynamic pairing code flow](#dynamic-pairing-code-flow) / [Static pairing code flow](#static-pairing-code-flow).

#### <a id="client--server-clientpair-retry"></a><a id="section-11.15.7"></a>11.15.7. Client → Server: `client/pair-retry`

Asks for another [round](#rounds) of a [dynamic pairing code flow](#dynamic-pairing-code-flow) attempt. Sent in place of [`client/pair-confirm`](#client--server-clientpair-confirm) when `server_kc` fails to verify and the client admits another round.

No payload fields.

#### <a id="client--server-clientpair-confirm"></a><a id="section-11.15.8"></a>11.15.8. Client → Server: `client/pair-confirm`

Client's confirmation tag, plus (in the dynamic pairing code flow) the sealed opening of the earlier commitment. In code-based pairing, the client sends [`client/pair-finalize`](#client--server-clientpair-finalize) immediately after this message without waiting for a server response.

- `client_kc`: string - client's confirmation tag (64 bytes base64url-encoded, 86 characters). See [PAKE](#pake)
- `wrapped_nonce_B?`: string - 48-byte [wrapping](#wrapping) of the preimage of `commit_B` sent earlier in [`client/pair-init`](#client--server-clientpair-init), base64url-encoded (64 characters), required in the [dynamic pairing code flow](#dynamic-pairing-code-flow), absent otherwise

On receipt, the server verifies before processing [`client/pair-finalize`](#client--server-clientpair-finalize); see [Dynamic pairing code flow](#dynamic-pairing-code-flow) / [Static pairing code flow](#static-pairing-code-flow).

#### <a id="client--server-clientpair-finalize"></a><a id="section-11.15.9"></a>11.15.9. Client → Server: `client/pair-finalize`

Delivers the long-term PSK established by this pairing. In flows that include a PAKE round, this message is sent immediately after [`client/pair-confirm`](#client--server-clientpair-confirm) without waiting for a server response, and carries the PSK [wrapped](#wrapping) under the PAKE key. In the [pairing PSK flow](#pairing-psk-flow), it is sent immediately after [`client/pair-init`](#client--server-clientpair-init) without waiting for a server response, carrying the PSK directly. Exactly one of the two fields is present.

- `long_term_psk?`: string - 43-character base64url-encoded 32-byte [long-term PSK](#definitions) (no padding), required in the [pairing PSK flow](#pairing-psk-flow), absent otherwise
- `wrapped_psk?`: string - 64-character base64url-encoded 48-byte [wrapping](#wrapping) of the new [long-term PSK](#definitions) (no padding), required in the code-based flows, absent otherwise

#### <a id="server--client-serverpair-finalize"></a><a id="section-11.15.10"></a>11.15.10. Server → Client: `server/pair-finalize`

Acknowledges that the server has persisted the pairing record. After receiving this message, the client persists its own record.

No payload fields.

#### <a id="client--server-pairabort"></a><a id="section-11.15.11"></a>11.15.11. Client ↔ Server: `pair/abort`

Aborts a pairing attempt, started or not. With reason `'concurrent_attempt'` the sender closes the connection after sending, otherwise the connection stays open. A `pair/abort` received after the receiver has itself ended the attempt has no effect. An unrecognized `reason` is not a protocol error.

- `pairing_index?`: integer - see [Pairing index](#messages), required if the client is the sender, absent otherwise
- `reason`: string - one of:
  - `'attempt_timeout'` (client) - the pairing attempt did not complete within the [attempt timeout](#entering-and-leaving-pairing)
  - `'concurrent_attempt'` (client) - another pairing attempt is already in progress with this client, or the client rejected this pairing (see [Multiple servers](#multiple-servers-server-initiated))
  - `'method_not_supported'` (client) - the server's activity set and `pairing.method` are not a permitted combination for the matched PSK, or `pairing.method` names a method the client does not currently offer, or `pairing.format` names an emission format the client does not currently offer
  - `'pairing_code_mismatch'` (client or server) - PAKE key-confirmation failed
  - `'user_cancelled'` (client or server) - operator aborted the pairing through a local UI

## <a id="player-messages"></a><a id="section-12"></a>12. Player messages
This section describes messages specific to clients with the `player` role, which handle audio output and synchronized playback. Player clients receive timestamped audio data, manage their own volume and mute state, and can change their preferred audio format based on their capabilities and current conditions.

Volume values (0-100) represent perceived loudness, not linear amplitude (e.g., volume 50 should be perceived as half as loud as volume 100). Clients SHOULD convert volume to a linear amplitude (the gain applied to samples, where 1.0 is full scale and 0 is silent) as `amplitude = (volume / 100)^1.5`. To avoid audible clicks, clients SHOULD apply volume changes over a short ramp.

`volume` and `muted` are independent: a volume change (via [`server/command`](#server--client-servercommand) or a group volume command) MUST NOT clear the mute state.

### <a id="client--server-clienthello-playerv1-support-object"></a><a id="section-12.1"></a>12.1. Client → Server: `client/hello` player@v1 support object

The `player@v1_support` object in [`client/hello`](#client--server-clienthello) has this structure:

- `player@v1_support`: object
  - `supported_formats`: object[] - non-empty list of supported audio formats in priority order (first is preferred)
    - `codec`: 'opus' | 'flac' | 'pcm' - codec identifier. Servers MUST ignore entries whose `codec` they do not recognize, also when that leaves none
    - `channels`: integer - supported number of channels, range 1-8 (e.g., 1 = mono, 2 = stereo); 1 or 2 for `'opus'`
    - `sample_rate`: integer - sample rate in Hz (e.g., 44100)
    - `bit_depth`: integer - bit depth for this format (e.g., 16, 24); meaningful for `'pcm'` and `'flac'` only, any integer for `'opus'`, where its value is ignored
  - `buffer_capacity`: integer - maximum total size in bytes of outstanding audio chunks, as defined in [Player buffer accounting](#player-buffer-accounting), greater than 0

A format is one of the `supported_formats` entries when an entry has the same `codec`, `channels` and `sample_rate`, and for `'pcm'` and `'flac'` the same `bit_depth`.

Servers MUST support `'flac'` at every combination of a `bit_depth` of 16 or 24, 1 or 2 `channels`, and a `sample_rate` of 44100 or 48000, MUST support `'pcm'` at the same combinations with a `bit_depth` of 16, and MAY support other formats, including `'opus'`. Players are not told which codecs a server supports; the server selects only among the formats it can produce, as described below. A server that can produce none of the `supported_formats` entries SHOULD NOT activate `player@v1`.

**Note:** Opus is covered by third-party patents. Implementers that ship `'opus'` in a commercial product are responsible for any license fees that apply; the patent pool does not target open-source software distributed independently from a hardware device.

For each [`stream/start`](#server--client-streamstart) the server SHOULD select the [`format`](#client--server-clientstate-player-object) the player's state currently prefers when one is set and the server can produce it for the current track, and otherwise the highest-priority `supported_formats` entry it can produce. It MAY select a different entry when warranted, for example to match a track's native sample rate and avoid resampling or to apply an operator-configured format, and MAY switch formats on a later track by sending a new `stream/start`.

**PCM encoding convention:** For the `'pcm'` codec, samples are encoded as little-endian signed integers (two's complement). 24-bit samples are packed as 3 bytes per sample.

**Codec framing:** Each binary audio chunk carries whole codec units; a unit never spans chunks. Per codec:

- `'pcm'` - any whole number of PCM frames (one frame = one sample across all channels), interleaved by channel, encoded per the convention above. `codec_header` is absent.
- `'flac'` - one or more complete FLAC frames. `codec_header` is required and decodes to exactly 42 bytes: the `fLaC` stream marker followed by a STREAMINFO metadata block whose sample rate, channels and bit depth match [`stream/start`](#server--client-streamstart). Any other `codec_header` is a protocol error: the client MUST close the connection. The client MUST ignore the block's last-metadata-block flag.
- `'opus'` - exactly one Opus packet ([RFC 6716](https://www.rfc-editor.org/rfc/rfc6716)) per chunk, with no container. `codec_header` is absent; the decoder is configured from the negotiated `sample_rate` and `channels` in [`stream/start`](#server--client-streamstart).

`codec_header` uses standard Base64 ([RFC 4648 section 4](https://www.rfc-editor.org/rfc/rfc4648#section-4), padding included).

### <a id="client--server-clientstate-player-object"></a><a id="section-12.2"></a>12.2. Client → Server: `client/state` player object

Informs the server of player-specific state changes. Only for clients whose `player` role is active.

State updates MUST be sent whenever a field in the `player` state object changes, including when the volume was changed through a `server/command` or via device controls.

The `player` object in [`client/state`](#client--server-clientstate) has this structure:

- `player`: object
  - `volume?`: integer - range 0-100, required if `'volume'` is in `supported_commands`
  - `muted?`: boolean - mute state, required if `'mute'` is in `supported_commands`
  - `output_delay_ms`: integer - output delay in milliseconds, range 0-5000
  - `required_lead_time_ms`: integer - minimum startup lead time in milliseconds (e.g., codec init, decode warmup, audio backend buffering, DAC latency), non-negative. Measured from the server transmit time of the start/restart trigger (the `server_transmitted` field in [`stream/start`](#server--client-streamstart) or [`stream/clear`](#server--client-streamclear)) to the playback timestamp of the first audio chunk that can be played in full. The server treats this as a hint and MAY give less lead, except for a `stream/clear` with `from_timestamp` (see [Server audio send constraints](#server-audio-send-constraints))
  - `min_buffer_ms`: integer - requested minimum ongoing buffer duration in milliseconds, range 0-5000, during playback (primarily for live streams), used to absorb network jitter and ongoing decode/playback timing variance. See [Measuring timing parameters](#client--server-clientstate-player-object)
  - `supported_commands`: string[] - subset of: `'volume'`, `'mute'`, `'set_output_delay'`, `'set_multichannel_group'`, empty when the player accepts no commands
  - `format?`: object - the format the player currently prefers, which MUST be one of the entries in [`supported_formats`](#client--server-clienthello-playerv1-support-object), absent when it has no overridden preference. Servers MUST treat a `format` that is not one of these entries as absent. See [format-selection rules](#client--server-clienthello-playerv1-support-object)
    - `codec`: 'opus' | 'flac' | 'pcm' - codec identifier. Servers MUST treat a `format` whose `codec` they do not recognize as absent
    - `channels`: integer - number of channels (e.g., 1 = mono, 2 = stereo)
    - `sample_rate`: integer - sample rate in Hz (e.g., 44100, 48000)
    - `bit_depth`: integer - bit depth (e.g., 16, 24); meaningful for `'pcm'` and `'flac'` only, any integer for `'opus'`, where its value is ignored
  - `multichannel_group?`: object - the [multichannel group](#multichannel-groups) this player is a member of, absent when it is a member of none
    - `id`: string - identifier of the multichannel group: 32 bytes, base64url-encoded without padding (43 characters). Whoever forms the multichannel group, a server or the device itself, MUST draw them from a [CSPRNG](#definitions). A value that is not 43 base64url characters is a protocol error: the receiver MUST close the connection
    - `name?`: string - friendly name of the multichannel group, [plain text](#definitions), absent when the multichannel group has no name. MUST be at most 64 bytes in UTF-8
    - `speakers`: object[] - the speakers this player drives in the multichannel group, 1-8 entries, in the order of the channels in its stream
      - `channel`: string - the [channel](#multichannel-groups) the speaker plays. MUST be at most 32 bytes in UTF-8

**Supported commands:** `supported_commands` advertises settability, not reportability. It lists the commands the server MAY send, and a player MAY report `volume` or `muted` without offering the matching command: an amplifier with a physical volume knob reports the position it is set to but cannot be set remotely. Capability also cannot be inferred from field presence, since `output_delay_ms` is never optional, whether or not `'set_output_delay'` is offered. A server MUST NOT treat a reported `volume` or `muted` as settable while the matching command is absent from `supported_commands`, though it MAY still surface the reported value as read-only. A player MAY likewise report a `multichannel_group` without listing `'set_multichannel_group'`, such as one set up in its firmware. A server MUST NOT treat that multichannel group as settable, though it MAY still use it as reported. A player that holds a [pairing record](#pairing-records) MUST NOT list `'set_multichannel_group'` on an [unpaired session](#definitions), as for [`'set_name'`](#server--client-servercommand). Servers MUST ignore `supported_commands` entries they do not recognize.

**Output delay:** The default is 0, meaning audio exits the device's audio port at the timestamp. `output_delay_ms` compensates for additional delay beyond the port (external speakers, amplifiers); it does not cover processing delays before the port (DAC latency, audio buffers), which the client compensates itself. Negative values are not supported and should never be required for any compliant implementation. Clients MUST persist `output_delay_ms` locally across reboots and server reconnections. Clients MAY update `output_delay_ms` and `supported_commands` when audio output changes (e.g., external speaker connected), persisting separate delays per output. A server SHOULD send `'set_output_delay'` only when its operator changes the output delay. A client that holds a [pairing record](#pairing-records) MUST NOT list `'set_output_delay'` on an [unpaired session](#definitions). A client that holds none MAY list it there, until it is paired. Decreasing `output_delay_ms` moves output later and can temporarily leave more audio buffered than `buffer_capacity`, because the server may already have sent audio using the previous delay. Clients MUST remain operational when handling this temporary excess. They MAY drop audio and resynchronize, and SHOULD avoid audible interruptions.

**Volume and mute:** Persisting `volume` and `muted` across reboots is RECOMMENDED for players. A server MUST NOT assume these values are unchanged after a reconnect.

**Timing parameters:** Clients MAY update `required_lead_time_ms` and `min_buffer_ms` at any time (e.g., after empirically measuring lead time post-warmup, or when network conditions change). A [`stream/clear`](#server--client-streamclear) without `from_timestamp` (seek or track jump) restarts on an already-running pipeline, so it often needs less warmup than a [`stream/start`](#server--client-streamstart) that begins a new stream. A client MAY lower its reported `required_lead_time_ms` while a stream is running and raise it again before the next one begins. While a stream is running, the reported value MUST be at least the most audio the client can have buffered in its audio backend (e.g., a driver or hardware buffer) that still plays after a [`stream/clear`](#server--client-streamclear-player). Servers MUST factor in updated values for subsequent playback timing. Clients SHOULD debounce measurements locally before changing the reported timing parameters, updating them only after a shift in conditions appears sustained, not on transient fluctuations.

**Measuring timing parameters:** A player derives `min_buffer_ms` from the distribution of arrival delay across audio chunks. Every chunk carries [`send_ahead`](#server--client-audio-chunks-binary); a chunk's delay is `arrival - compute_client_time(timestamp - send_ahead)`, where `arrival` is the player's local receive time (see [Receive timestamps](#receive-timestamps)) and `compute_client_time` is the [time filter](#clock-synchronization)'s server-to-local mapping. Players SHOULD size `min_buffer_ms` from the upper tail of the distribution, measured over a window long enough to include intermittent interference. `required_lead_time_ms` is not derivable from this distribution alone: it is measured from a start trigger, and the chunks following a [`stream/start`](#server--client-streamstart) that begins buffering from empty arrive under burst conditions that do not represent steady-state delay.

**Format preference:** When `format` changes while a `player` stream is active, the server re-derives the stream format and sends a [`stream/start`](#server--client-streamstart) if it changed; with no active stream, the preference applies to the next stream the server starts (see [`stream/start`](#server--client-streamstart)), and the server MUST NOT start one in response. Clients can use this to adapt to changing network conditions or CPU constraints. The server maintains separate encoding for each client, allowing heterogeneous device capabilities within the same group.

### <a id="server--client-servercommand-player-object"></a><a id="section-12.3"></a>12.3. Server → Client: `server/command` player object

Request the player to perform an action (e.g., change volume or mute state).

The `player` object in [`server/command`](#server--client-servercommand) has this structure:

- `player`: object
  - `command`: 'volume' | 'mute' | 'set_output_delay' | 'set_multichannel_group' - MUST be listed in `supported_commands` from the latest player state the server received in [`client/state`](#client--server-clientstate-player-object); commands absent from the client's current `supported_commands` are ignored by the client
  - `volume?`: integer - volume range 0-100, required if `command` is `'volume'`, absent otherwise
  - `mute?`: boolean - true to mute, false to unmute, required if `command` is `'mute'`, absent otherwise
  - `output_delay_ms?`: integer - delay in milliseconds, range 0-5000, required if `command` is `'set_output_delay'`, absent otherwise
  - `multichannel_group?`: object - the multichannel group to store, structured like the [`multichannel_group`](#client--server-clientstate-player-object) field of the player state, only if `command` is `'set_multichannel_group'`, where leaving it out removes the stored multichannel group

The server MUST NOT send a player command to a client before that client has sent its initial [`client/state`](#client--server-clientstate).

### <a id="server--client-streamstart-player-object"></a><a id="section-12.4"></a>12.4. Server → Client: `stream/start` player object

The `player` object in [`stream/start`](#server--client-streamstart) has this structure:

- `player`: object
  - `codec`: 'opus' | 'flac' | 'pcm' - codec to be used
  - `sample_rate`: integer - sample rate to be used
  - `channels`: integer - channels to be used
  - `bit_depth`: integer - bit depth to be used; any integer for `'opus'`, where its value is ignored
  - `codec_header?`: string - codec header encoded as standard Base64, if necessary (e.g., FLAC)

The format MUST be one the client listed in its [`supported_formats`](#client--server-clienthello-playerv1-support-object). A `stream/start` whose format is not one of the `supported_formats` entries is a protocol error: the client MUST close the connection.

When the `player` object changes the format of an active stream, chunks sent before this message are in the previous format and chunks sent after it are in the new format. Servers SHOULD timestamp the first chunk in the new format to start where the last chunk in the previous format ends on the existing timeline, MUST NOT timestamp it to start earlier, and MUST NOT resend audio already sent. A [`stream/clear`](#server--client-streamclear-player) without `from_timestamp` that clears the `player` stream starts a new timeline. The format change rules for timestamps and resending audio apply only to chunks on the same timeline.

Clients MUST keep buffered chunks and decode each chunk in the format that was in effect when it was received, and SHOULD switch their output between formats without adding a gap. A player that cannot switch its output between the formats it lists without a gap SHOULD list a single `sample_rate` and `channels` in [`supported_formats`](#client--server-clienthello-playerv1-support-object), in which case the server resamples for it.

### <a id="server--client-streamclear-player"></a><a id="section-12.5"></a>12.5. Server → Client: `stream/clear` player

When [`stream/clear`](#server--client-streamclear) includes the `player` role, clients MUST clear all buffered audio chunks and continue with chunks received after this message.

When the message carries `from_timestamp`, clients MUST instead discard only the buffered chunks whose timestamp is at or after `from_timestamp`, keep playing the earlier chunks without interruption, and continue with chunks received after this message. Discarded chunks count as never sent. If audio at or after `from_timestamp` is already buffered in the client's audio backend and the client cannot discard it, that audio still plays, and the client MUST drop the audio of chunks received after this message up to where it ends. The first chunk after this message can therefore have an earlier timestamp than chunks received before it. The clear does not change the stream's format: chunks after it use the format of the latest `stream/start`. Servers MUST set `from_timestamp` to the timestamp of a chunk they sent in the current stream. If the server sends another chunk before it next clears or ends the `player` stream, it SHOULD timestamp the first such chunk to start at `from_timestamp` and MUST NOT timestamp it to start earlier.

### <a id="server--client-audio-chunks-binary"></a><a id="section-12.6"></a>12.6. Server → Client: Audio chunks (binary)

Servers MUST NOT send audio chunks outside an active player stream.

During an active stream, unavailable clients SHOULD discard otherwise valid audio data and MUST NOT close solely for its arrival.

- Byte 0: message type `4` (uint8)
- Bytes 1-8: timestamp (big-endian int64) - server clock time in microseconds when the first sample should be output
- Bytes 9-12: send_ahead (big-endian uint32) - microseconds from the server's transmission of this message to `timestamp`
- Rest of bytes: encoded audio

An audio chunk shorter than 13 bytes is a protocol error: the client MUST close the connection.

The timestamp indicates when the first audio sample in this chunk should be output. For codecs with encoder delay, it refers to the first sample the decoder will emit for the chunk. Clients MUST translate this server timestamp to their local clock using the [time filter](#clock-synchronization), subtracting their [`output_delay_ms`](#client--server-clientstate-player-object) from the timestamp. Clients SHOULD compensate for any known processing delays (e.g., DAC latency, audio buffer delays) by accounting for these delays when submitting audio to the hardware.

`send_ahead` reports the lead the server had in hand when it sent the chunk: its transmit time is `timestamp - send_ahead` in the server's clock, taken as described in [Transmit timestamps](#transmit-timestamps). The field saturates rather than wrapping: a server MUST send `0` when it transmits at or after `timestamp`, and `4294967295` when the true lead exceeds what the field can represent (about 71 minutes). Both saturation values report that no lead was measured, not a lead of that length, so a player MUST NOT use a chunk carrying either as a delay sample.

`send_ahead` carries no scheduling meaning and MUST NOT affect when the chunk is played; players use it only to measure arrival delay (see [Measuring timing parameters](#client--server-clientstate-player-object)).

## <a id="multichannel-groups"></a><a id="section-13"></a>13. Multichannel groups

A [multichannel group](#definitions) is stored on each of its members, so every server can find it without the operator setting it up again. A server stores it with `'set_multichannel_group'`, which replaces the stored multichannel group as a whole, or removes it when the command carries no `multichannel_group`. The client MUST persist its multichannel group across reboots and server reconnections and report it in [`multichannel_group`](#client--server-clientstate-player-object). A server SHOULD send `'set_multichannel_group'` only when its operator changes the multichannel group, also to a member that missed that change while disconnected. When servers disagree, the last `'set_multichannel_group'` the client received wins.

A multichannel group does not change what the client plays. The client plays the stream the server sends, as any player, and MUST NOT select or remap channels itself.

**Channels:** A `channel` names one of the speaker positions of the FLAC channel mask ([RFC 9639 section 8.6.2](https://www.rfc-editor.org/rfc/rfc9639#section-8.6.2)):

- `'front_left'`, `'front_right'` - also the left and right channels of stereo audio
- `'front_center'` - also the center channel of 3-channel audio
- `'lfe'` - low-frequency effects, played by a subwoofer
- `'back_left'`, `'back_right'` - also the surround channels of 5- and 6-channel audio
- `'front_left_of_center'`, `'front_right_of_center'`
- `'back_center'`
- `'side_left'`, `'side_right'`
- `'top_center'`
- `'top_front_left'`, `'top_front_center'`, `'top_front_right'`
- `'top_rear_left'`, `'top_rear_center'`, `'top_rear_right'`

Several speakers MAY play the same channel, such as two subwoofers. A `channel` the receiver does not recognize is not an error: a client stores and reports it unchanged, and a server sends that speaker silence.

**Server behavior:** A server MAY ignore multichannel groups and use each player on its own. A server that uses them:

- Forms a multichannel group only from players that list `'set_multichannel_group'` in `supported_commands`, and gives a player more than one speaker only when its `supported_formats` include a format with that many channels. It draws a new `id` and sends `'set_multichannel_group'` to every member. The `id` stays the same while the multichannel group exists, also when its name, members, or channels change.
- Treats the players that report the same `id` as one multichannel group, including one that another server formed or that was set up on the players. It uses the reported values and does not ask the operator to set up the multichannel group again.
- Plays to a multichannel group by putting its available members in one [group](#definitions). Leaving that group, through `available: false` or `client/leave`, follows the same rules as for any client and does not remove a member from its multichannel group. A `'switch'` from a member moves the available members together.
- Sends each member a stream with one channel per entry of its `speakers`, carrying their channels in that order. A member with a single speaker MAY instead get a stream with more channels that all carry its channel.
- Keeps the multichannel group while a member is disconnected or unavailable. When no available member plays a channel of the audio, the server SHOULD either mix that channel into the channels of the other members or send a member the stream it would get outside a multichannel group. For example, while one player of a stereo pair is away, the other plays both channels.
- Removes a multichannel group by sending every member a `'set_multichannel_group'` without `multichannel_group`, and removes a single member the same way. A member that misses a change to its multichannel group while disconnected still reports the old values when it comes back, and the server SHOULD then send it the change. A multichannel group whose members do not list `'set_multichannel_group'` can only be changed on the device.
- Treats members that report different names for the same `id`, such as after a rename one of them missed, as one multichannel group, and MAY show any of these names.

## <a id="playback-synchronization"></a><a id="section-14"></a>14. Playback synchronization

This section defines rules that require all implementations to provide a good experience, keeping playback seamlessly synchronized between speakers. While implementations can choose their own strategy, this section describes the minimal requirements that must be met by players. For a recommended strategy that is compliant, see the [Suggested correction strategy](#suggested-correction-strategy) subsection below.

### <a id="correction-quality"></a><a id="section-14.1"></a>14.1. Correction quality

- **Steady state:** Playback is in steady state from 10 seconds after the last disturbance. Disturbances are a new connection, a [`stream/start`](#server--client-streamstart) that begins buffering from empty, a [`stream/clear`](#server--client-streamclear) without `from_timestamp`, recovery from a buffer underrun, a change to [`output_delay_ms`](#client--server-clientstate-player-object), a change of the audio output device or its latency, and a time filter update that moves the [error](#sync-accuracy) outside ±1 ms.
- **Inaudible corrections:** In steady state, individual corrections MUST NOT produce audible noise, warble, or distortion during normal listening.
- **Maximum speed deviation:** The effective playback speed MUST stay within ±0.5% of normal speed, measured as a sliding average over 150 ms. This bounds continuous correction. A discrete one-shot resynchronization outside steady state is not a speed deviation and is exempt.
- **Soft correction:** When the [error](#sync-accuracy) leaves ±1 ms during playback and the speed cap allows bringing it back within ±1 ms in 10 seconds, players SHOULD soft-correct it instead of resynchronizing in one shot.

### <a id="sync-accuracy"></a><a id="section-14.2"></a>14.2. Sync accuracy

Sync accuracy is measured at the audio output, against what the time filter predicts the local time should be (not against the true server clock). Use of the [time filter](#clock-synchronization) is required to meet these minimum standards. The error is the absolute difference between when a sample actually plays in the client's local clock and the local time the time filter predicts for that sample's server timestamp, minus the configured [`output_delay_ms`](#client--server-clientstate-player-object).

Each client is responsible for maintaining its own synchronization with the server's timestamps.

- **Accuracy floor:** In steady state, implementations MUST keep this error within ±1 ms.
- **Accuracy target:** Implementations SHOULD aim for ±0.5 ms.
- Clients subtract their [`output_delay_ms`](#client--server-clientstate-player-object) from server timestamps before scheduling playback.
- Audio chunks may arrive with timestamps in the past due to network delays or buffering; clients SHOULD drop these late chunks to maintain sync.

### <a id="startup-behavior"></a><a id="section-14.3"></a>14.3. Startup behavior

- **No startup warble:** During startup, the client MUST NOT produce audible pitch modulation, warble, or other transient artifacts in the audio output.

### <a id="server-audio-send-constraints"></a><a id="section-14.4"></a>14.4. Server audio send constraints

[`required_lead_time_ms`](#client--server-clientstate-player-object) and [`min_buffer_ms`](#client--server-clientstate-player-object) are reported via [`client/state`](#client--server-clientstate-player-object). Players SHOULD report the lowest values that reliably prevent buffer underruns and start-of-stream truncation under expected conditions, to ensure the lowest possible latency for real-time applications. Players SHOULD factor expected network delay/jitter (small on LAN/Wi-Fi, larger for remote or high-latency clients) into both values, and MUST NOT include `output_delay_ms` in either; the server applies `output_delay_ms` separately when calculating send-ahead.

- **Chunk duration bounds:** A server MUST NOT send an audio chunk longer than 150 ms, and SHOULD NOT send one shorter than 15 ms (the final chunk of a stream or the chunk before a format change MAY be shorter).
- The server sends audio to late-joining clients with future timestamps only, allowing them to buffer and start playback in sync with existing clients.
- After a [`stream/start`](#server--client-streamstart) that begins buffering from empty (a new stream, or the first after a [`stream/end`](#server--client-streamend)) or a [`stream/clear`](#server--client-streamclear) without `from_timestamp`, servers MUST schedule the first audio timestamp far enough in the future to satisfy each player's minimum send-ahead specified below. An in-place `stream/start` configuration update on an active stream continues the existing timeline and does not re-apply the startup lead. For live streams the buffer cannot grow after playback begins, so the lead must already be reached before the first chunk plays. A `stream/clear` with `from_timestamp` also continues the existing timeline, and servers MUST set `from_timestamp` at least the larger of `min_buffer_ms` and `required_lead_time_ms`, plus `output_delay_ms`, after its `server_transmitted`.
- Servers factor in each client's [`output_delay_ms`](#client--server-clientstate-player-object) when calculating how far ahead to send audio, keeping effective buffer headroom constant.
- `required_lead_time_ms` is a hint that keeps the start of the stream from being cut off. The server schedules the first chunk at least `min_buffer_ms + output_delay_ms` ahead, and SHOULD extend the lead toward `required_lead_time_ms` only when doing so adds no latency, i.e., for buffered sources but not live streams.
- For grouped playback, use a common send-ahead equal to the maximum per-player send-ahead across grouped players. Recompute when players join, leave, or update their timing parameters.
- When the maximum decreases mid-stream (player leaves group, or updates timing), the server MAY keep the current send-ahead unchanged or reduce it toward the new maximum. The choice depends on implementation priorities (lowest latency vs. glitchless audio).
- Especially for live streams, servers MUST schedule timestamps so each player's queued audio duration stays at or above its `min_buffer_ms`. `buffer_capacity` is a hard per-player byte cap and may reduce the effective queued duration below the requested `min_buffer_ms` when the negotiated codec's byte rate would otherwise exceed it.
- When timing updates or joining players increase the required send-ahead during live playback, players MAY temporarily fall below their requested `min_buffer_ms`. The server SHOULD restore the requested minimum, subject to `buffer_capacity`.
- For buffered streams, prefer filling each player's queue near `buffer_capacity` to maximize stability.
- Servers MUST NOT send audio that would exceed `buffer_capacity` under the accounting rules below.
- Servers MAY rate-limit, debounce, or coalesce a player's timing updates to prevent disruption from frequent or small changes.

### <a id="player-buffer-accounting"></a><a id="section-14.5"></a>14.5. Player buffer accounting

Count only each audio chunk's 13-byte header and encoded payload. The server MUST NOT start sending a chunk if its full size plus the current count would exceed `buffer_capacity`. Count each chunk in full while transmission is unfinished or its completion time is in the future on the server's clock, regardless of decoding, partial playback, or discarded audio.

To calculate completion time, convert the latest `output_delay_ms` received in `client/state` to microseconds and subtract it from the timestamp plus duration. Calculate duration in microseconds from decoded samples per channel and the sample rate under which the chunk was sent. The count starts empty. Sending a player `stream/clear` without `from_timestamp` or a `stream/end` resets it, removing previously sent chunks. A `stream/clear` with `from_timestamp` removes only the chunks it discards. A delay update recalculates completion times for all chunks sent since the last reset, including previously excluded chunks. An in-place `stream/start` does not reset the count or change earlier chunks' durations.

### <a id="suggested-correction-strategy"></a><a id="section-14.6"></a>14.6. Suggested correction strategy

This is one valid correction strategy for clients with the `player` role: discrete sample deletion and insertion. It is an example, not a requirement, and is intended for sample rates of 44.1 kHz and above. New implementers can use it as a starting point, especially where CPU or memory is limited: it needs no interpolation and leaves the audio bit-exact except at the moments it corrects.

Other strategies are allowed and encouraged as long as they meet the rules in this section. For example, asynchronous sample-rate conversion (ASRC) continuously resamples the stream to track the clock, trading CPU/DSP load for lower steady-state distortion than discrete frame drops.

#### <a id="sample-deletion-and-insertion"></a><a id="section-14.6.1"></a>14.6.1. Sample deletion and insertion

The player renders decoded frames at their server timestamps translated to local time by the [time filter](#clock-synchronization), and corrects accumulated drift by occasionally deleting or duplicating whole frames. At realistic clock drift these corrections are small and infrequent (a few per second) and individually inaudible. A **frame** is one sample across all channels (e.g., one stereo pair).

**Soft correction:** Per decoded chunk:

1. Measure the time error between when the chunk is scheduled to play (its server timestamp via the time filter) and where the renderer will reach it in the output buffer.
2. If the absolute error is below the dead band (~100 µs), output the chunk unchanged.
3. Otherwise correct by `N` frames: if playback is running late (the chunk reaches the output after its scheduled local time), drop `N` frames to catch up; if running early, duplicate `N` frames to wait. Residual error beyond the step carries to the next chunk.

**Choosing N:** Use the smallest `N` that keeps up with drift, scaled to hold the step duration constant across sample rates: `N = max(1, round(21 µs × sample_rate_hz / 1000000))` (N=1 at 44.1 and 48 kHz, 2 at 96 kHz, 4 at 192 kHz). This example limits each chunk's correction to ±0.5%: `N ≤ floor(0.005 × samples_in_chunk)`. Keep `N` small; at realistic drift any `N` in this range stays masked. Raise `N` up to this limit when a larger error needs it to come back within ±1 ms in 10 seconds.

**Drop** removes the `N` frames and lets the neighbouring frames abut. **Duplicate** repeats a boundary frame `N` times. The output is the original samples with `N` removed or `N` repeated, bit-exact everywhere else.

**Large errors and startup:** When the error is too large for soft correction to bring back within ±1 ms in 10 seconds, or on a new connection, [`stream/start`](#server--client-streamstart), [`stream/clear`](#server--client-streamclear) without `from_timestamp`, or recovery from underrun, snap to the correct position in one shot instead of soft-correcting: if playback is late, drop a leading prefix equal to the excess; if early, insert silence of the equivalent duration.

## <a id="source-messages"></a><a id="section-15"></a>15. Source messages
This section describes messages specific to clients with the `source` role, which capture audio from a local input (e.g., AUX/line-in, turntable preamp, Bluetooth receiver, or microphone) and stream it to the server. Unlike other roles, a source sends audio to the server; the server remains the single place that resamples, transcodes, mixes, buffers, and distributes audio to output players. Sources stay simple: they capture and encode audio, report whether they have input audio to offer, and stream timestamped audio chunks.

A device MAY implement both the `source` and `player` roles (e.g., a speaker with a local AUX input forwarded into Sendspin). Such a device MUST NOT play its captured input locally. Like every player, it outputs only the stream the server distributes, so its output stays in sync with the rest of the group.

**Note:** The `source` role (capturing input *into* Sendspin) is distinct from a client reporting [`available: false`](#external-source-handling), which marks a client that has been taken over by a non-Sendspin system.

A source client uses the same [clock synchronization](#clock-synchronization) mechanism as all clients. It timestamps each binary source audio chunk in the server time domain by inverting the filter's server-to-local mapping (`t_local = compute_client_time(t_server)`): for a capture at local time `t_capture` it sends the `t_server` that maps to it. The mapping is linear in the filter's offset and drift, so this inverse is well-defined; apply both offset and drift, not offset alone.

**Unpaired access:** As `source@v1` exposes the server's audio stack to arbitrary input, activating it for an unauthenticated device requires explicit [approval](#unpaired-access). Approval implied by other use of the device, such as starting playback on it, does not extend to `source@v1`: the server leaves the role out of [`active_roles`](#server--client-serveractivate) until explicit approval. Clients with a privacy-sensitive input such as a microphone MUST ship either with unpaired access disabled or with `source@v1` listed in `supported_roles` only on a [paired session](#definitions). When pairing promotes a session on which the client left `source@v1` out of `supported_roles`, the client MAY close the connection with [`client/goodbye`](#client--server-clientgoodbye) reason `'restart'` after it receives the `server/activate` that follows the [re-handshake](#re-handshake) to the long-term PSK, so its next `client/hello` lists the role.

### <a id="server--client-serverhello-sourcev1-support-object"></a><a id="section-15.1"></a>15.1. Server → Client: `server/hello` source@v1 support object

The `source@v1_support` object in [`server/hello`](#server--client-serverhello) has this structure:

- `source@v1_support`: object
  - `supported_codecs`: string[] - non-empty list of codecs the server accepts in `client-stream/start`, each `'opus'`, `'flac'`, or `'pcm'`; MUST include `'flac'` and `'pcm'`

A source MUST ignore codec identifiers it does not recognize.

Servers MUST accept `'flac'` and `'pcm'` input and MAY accept `'opus'`. A server that supports the `source@v1` role MUST list the codecs it accepts in the [`source@v1_support`](#server--client-serverhello-sourcev1-support-object) object of `server/hello`. A source MUST announce only a listed codec in `client-stream/start` and MUST be able to produce `'flac'` or `'pcm'`, so that it shares a codec with every server.

**Note:** Opus is covered by third-party patents. Implementers that ship `'opus'` in a commercial product are responsible for any license fees that apply; the patent pool does not target open-source software distributed independently from a hardware device.

A source announces its input format in [`client-stream/start`](#client--server-client-streamstart-source-object); beyond the server's codec list there is no negotiation. Servers MUST accept `'flac'` and `'pcm'` at every combination of a `bit_depth` of 16 or 24, 1 or 2 `channels`, and a `sample_rate` of 16000, 44100, or 48000, and MAY accept other formats. A source SHOULD announce a format within this set.

While the `source` role is active, a server that does not accept an announced format, including one announced to replace the format of an open input stream, MUST send `command: 'stop'` with `unsupported_format: true`. A source that receives this `'stop'` MUST announce a format within this set in later `client-stream/start` messages, or decline the start if it cannot produce one. A server that still wants the input stream SHOULD send `command: 'start'` again once it receives the `client-stream/end` that follows this `'stop'`, and SHOULD NOT do so after a second such `'stop'`.

### <a id="client--server-clientstate-source-object"></a><a id="section-15.2"></a>15.2. Client → Server: `client/state` source object

The `source` object in [`client/state`](#client--server-clientstate) has this structure:

- `source`: object
  - `signal`: 'present' | 'absent' - whether the source currently has input audio to offer
  - `supported_commands?`: string[] - commands the source accepts besides `'start'` and `'stop'`, subset of: `'set_name'`, absent when it accepts none. Servers MUST ignore entries they do not recognize
  - `name?`: string - name of the input, such as "Record player", [plain text](#definitions), absent when the input has no name. MUST be at most 64 bytes in UTF-8

### <a id="server--client-servercommand-source-object"></a><a id="section-15.3"></a>15.3. Server → Client: `server/command` source object

The `source` object in [`server/command`](#server--client-servercommand) has this structure:

- `source`: object
  - `command`: 'start' | 'stop' | 'set_name' - `'set_name'` MUST be listed in `supported_commands` from the latest source state the server received in [`client/state`](#client--server-clientstate-source-object); a `'set_name'` absent from the client's current `supported_commands` is ignored by the client
  - `unsupported_format?`: boolean - true if the server does not accept the announced format, only if `command` is `'stop'`
  - `name?`: string - new name of the input, [plain text](#definitions), required if `command` is `'set_name'`, absent otherwise. MUST be at most 64 bytes in UTF-8. An empty string removes the name

#### <a id="source-command-semantics"></a><a id="section-15.3.1"></a>15.3.1. Source command semantics

- `command` controls whether this source streams to the server:
  - `'start'` - the server requests the source to open an input stream. The command authorizes at most one opening. The client SHOULD promptly send `client-stream/start` and then send source audio chunks, or decline the start.
  - `'stop'` - the server requests the source to stop streaming. The client MUST clear any pending start authorization, stop sending source audio chunks and, if its input stream is open, send `client-stream/end`.

A `'start'` received while a start authorization is pending or the input stream is open has no effect: it MUST NOT restart the stream or authorize a later reopening. A `'stop'` received with no pending start authorization and no open input stream is ignored, except that its `unsupported_format: true` still [limits the formats for later starts](#server--client-serverhello-sourcev1-support-object).

A client MAY decline a pending start authorization: it clears the authorization and sends `client-stream/end` without opening an input stream. The server treats a `client-stream/end` that lists `source` or omits `roles`, received while no input stream is open, as a decline.

The server MUST NOT send `'start'` unless the `source` role is active, `'playback'` is in the connection's [`activities`](#server--client-serveractivate), it has received a [`client/state`](#client--server-clientstate) containing the `source` object since it last sent a `server/activate` that added or re-added `source`, and the latest `client/state` it received reports `available: true`.

A client MUST ignore `'start'` received while it is unavailable or while `'playback'` is not in the connection's `activities`. Becoming available again does not resume streaming without a new `'start'`.

**Input name:** `'set_name'` names the input, apart from the [`name`](#client--server-clienthello) of the client: a speaker called "Living Room" can have an input called "Record player". The client MUST persist the name across reboots and server reconnections and report it in `name` on each of its connections. A server SHOULD send `'set_name'` only when its operator changes the input name. A client that holds a [pairing record](#pairing-records) MUST NOT list `'set_name'` on an [unpaired session](#definitions), as for the client's [`'set_name'`](#server--client-servercommand). `'set_name'` does not start or stop the input stream. A source whose input is fixed, such as an optical input, MAY report a `name` without listing `'set_name'`.

#### <a id="default-streaming-behavior"></a><a id="section-15.3.2"></a>15.3.2. Default streaming behavior

The default after the handshake is `'stop'`: a source MUST NOT stream until it receives `command: 'start'` from the server. The server is the only party that initiates streaming. A `client-stream/start` that opens an input stream without a corresponding server `'start'` is a protocol error: the server MUST close the connection.

Servers MUST NOT treat an otherwise valid `client-stream/start` as unsolicited solely because the corresponding `'start'` was sent before the server received the preceding `client-stream/end` or availability update. The command may have reached the client after that transition.

Streaming state is per-connection: a previously sent `'start'` does not survive reconnection, and a server that still wants the stream MUST send `command: 'start'` again.

A source reports `signal` in [`client/state`](#client--server-clientstate). It sets it from operator actions, such as a button or a sharing toggle, from detecting audio on its input, or from both. A source fed by another device through an audio-only connection, such as an analog line-in, SHOULD detect from the input audio whether that device is playing. The server MAY use a change to `'present'` as a hint to send `command: 'start'` and a change to `'absent'` as a hint to send `command: 'stop'`, but the decision is server policy. The first `signal` the server receives after the `source` role is activated, or after the client reports `available: true` again, counts as a change.

When the client receives a [`server/activate`](#server--client-serveractivate) removing `source` from `active_roles` or dropping `'playback'` from `activities`, it MUST clear any pending start authorization, stop sending chunks, and send `client-stream/end` if its input stream is open. After reactivation, the client MUST NOT resume streaming until it receives a new `'start'`.

A source that becomes unavailable MUST clear any pending start authorization. If its input stream is open, it MUST stop sending source audio chunks and send `client-stream/end` before reporting [`available: false`](#external-source-handling) in `client/state`. The server treats the transition as an implicit `'stop'`.

### <a id="client--server-client-streamstart-source-object"></a><a id="section-15.4"></a>15.4. Client → Server: `client-stream/start` source object

Announces the active input stream format and provides any required codec header data.

The `source` object in [`client-stream/start`](#client--server-client-streamstart) has this structure:

- `source`: object
  - `codec`: 'opus' | 'flac' | 'pcm' - codec to be used
  - `channels`: integer - number of channels, range 1-8; 1 or 2 for `'opus'`
  - `sample_rate`: integer - sample rate to be used
  - `bit_depth`: integer - any integer for `'opus'`, where its value is ignored
  - `codec_header?`: string - codec header encoded as standard Base64, if necessary (e.g., FLAC)

A `client-stream/start` with a `source` object received while an input stream is already open replaces the stream format in place.

**Channel order:** Channels are ordered as in FLAC ([RFC 9639 section 9.1.3](https://www.rfc-editor.org/rfc/rfc9639#section-9.1.3)) for every codec:

- 1: mono
- 2: left, right
- 3: left, right, center
- 4: front left, front right, back left, back right
- 5: front left, front right, front center, back/surround left, back/surround right
- 6: front left, front right, front center, LFE, back/surround left, back/surround right
- 7: front left, front right, front center, LFE, back center, side left, side right
- 8: front left, front right, front center, LFE, back left, back right, side left, side right

**PCM encoding convention:** For the `'pcm'` codec, samples are encoded as little-endian signed integers (two's complement). 24-bit samples are packed as 3 bytes per sample.

**Codec framing:** Each binary source audio chunk carries whole codec units; a unit never spans chunks. Per codec:

- `'pcm'` - any whole number of PCM frames (one frame = one sample across all channels), interleaved by channel, encoded per the convention above. `codec_header` is absent.
- `'flac'` - one or more complete FLAC frames. `codec_header` is required and decodes to exactly 42 bytes: the `fLaC` stream marker followed by a STREAMINFO metadata block whose sample rate, channels and bit depth match `client-stream/start`. Any other `codec_header` is a protocol error: the server MUST close the connection. The server MUST ignore the block's last-metadata-block flag.
- `'opus'` - exactly one Opus packet ([RFC 6716](https://www.rfc-editor.org/rfc/rfc6716)) per chunk, with no container. `codec_header` is absent; the decoder is configured from the announced `sample_rate` and `channels` in `client-stream/start`.

`codec_header` uses standard Base64 ([RFC 4648 section 4](https://www.rfc-editor.org/rfc/rfc4648#section-4), padding included).

### <a id="client--server-client-streamend-source"></a><a id="section-15.5"></a>15.5. Client → Server: `client-stream/end` source

A [`client-stream/end`](#client--server-client-streamend) that lists `source` or omits `roles` ends the current input stream. After sending one, the client MUST NOT send another `client-stream/start` with a `source` object until it receives a new server `'start'`. Source audio MUST NOT resume before that `client-stream/start`.

### <a id="client--server-source-audio-chunks-binary"></a><a id="section-15.6"></a>15.6. Client → Server: Source audio chunks (binary)

Receiving a source audio chunk without an open input stream, or while the latest [`client/state`](#client--server-clientstate) received by the server reports `available: false`, is a protocol error: the server MUST close the connection. The client's stream lifecycle messages, audio chunks, and availability updates are delivered in send order on the same connection, so network delay cannot move earlier chunks past `client-stream/end` or an availability update.

Clients MUST send `client-stream/start` before the first audio chunk. Sending `command: 'stop'`, removing the `source` role, or dropping `'playback'` does not itself close an input stream at the server. After any of these, the server MUST tolerate otherwise valid in-flight responses to a previously sent `'start'`, including `client-stream/start` and audio chunks, until it receives `client-stream/end`. It MAY discard audio payloads but MUST process `client-stream/start` and `client-stream/end` in received order.

- Byte 0: message type `12` (uint8)
- Bytes 1-8: timestamp (big-endian int64) - server clock time in microseconds when the first sample was captured
- Rest of bytes: encoded audio

A source audio chunk shorter than 9 bytes is a protocol error: the server MUST close the connection.

The timestamp indicates when the first audio sample in this chunk was captured (in server time domain). It is the best-effort time the audio reached the input (ADC). For codecs with encoder delay, it refers to the capture time of the first sample the decoder will emit for the chunk. The server MAY resample/transcode and then distribute the audio to players with its normal buffering and synchronization strategy.

A source MUST NOT send a chunk longer than 150 ms, and SHOULD NOT send one shorter than 5 ms (the final chunk before a `client-stream/end` MAY be shorter). After a network stall, clients SHOULD drop buffered backlog beyond a small bound and resume from live capture rather than burst stale audio.

Source timestamps are derived from the [time filter](#clock-synchronization)'s mapping, which it keeps re-estimating, so they may show discontinuities or drift (e.g., ADC clock variance). Server implementations SHOULD NOT assume perfectly continuous timestamps; the audio sample stream itself SHOULD remain continuous. Servers SHOULD estimate the source's effective sample rate from the delivered sample stream and use timestamps to anchor the stream in time and to detect gaps and discontinuities, not as per-chunk cut points. Servers SHOULD absorb rate deviations by resampling, keeping the correction inaudible.

## <a id="controller-messages"></a><a id="section-16"></a>16. Controller messages
This section describes messages specific to clients with the `controller` role, which enables the client to control the group this client is part of, and switch between groups.

Every client which lists the `controller` role in the `supported_roles` of the `client/hello` message MUST implement all messages in this section.

### <a id="client--server-clientcommand-controller-object"></a><a id="section-16.1"></a>16.1. Client → Server: `client/command` controller object

Control the group that's playing and switch groups. Only valid from clients whose `controller` role is active.

The `controller` object in [`client/command`](#client--server-clientcommand) has this structure:

- `controller`: object
  - `command`: 'play' | 'pause' | 'stop' | 'next' | 'previous' | 'volume' | 'mute' | 'repeat_off' | 'repeat_one' | 'repeat_all' | 'shuffle' | 'unshuffle' | 'switch' | 'seek' | 'seek_relative' - MUST be one of the values listed in `supported_commands` from the latest controller state the client received in [`server/state`](#server--client-serverstate-controller-object). The server MUST ignore commands absent from its current `supported_commands`
  - `volume?`: integer - volume range 0-100, required if `command` is `'volume'`, absent otherwise
  - `mute?`: boolean - true to mute, false to unmute, required if `command` is `'mute'`, absent otherwise
  - `position_ms?`: integer - absolute playback position in milliseconds, range 0 to [`seek_max_ms`](#server--client-serverstate-controller-object), required if `command` is `'seek'`, absent otherwise
  - `offset_ms?`: integer - signed offset in milliseconds from the current position (positive forward, negative backward), required if `command` is `'seek_relative'`, absent otherwise

#### <a id="command-behaviour"></a><a id="section-16.1.1"></a>16.1.1. Command behaviour

- `'play'` - resume playback from current position. If nothing is currently playing, the server SHOULD resume the group's last playing media. The server SHOULD retain this history across server and client reboots
- `'pause'` - pause playback at current position
- `'stop'` - stop playback and reset position to beginning
- `'next'` - skip to next track, chapter, etc.
- `'previous'` - skip to previous track, chapter, restart current, etc.
- `'volume'` - set group volume (requires `volume` parameter)
- `'mute'` - set group mute state (requires `mute` parameter)
- `'repeat_off'` - disable repeat mode
- `'repeat_one'` - repeat the current track continuously
- `'repeat_all'` - repeat all tracks continuously
- `'shuffle'` - randomize playback order
- `'unshuffle'` - restore original playback order
- `'switch'` - move this client to the next group in a predefined cycle as described [below](#switch-command-cycle)
- `'seek'` - seek to an absolute position. The client MUST include `position_ms`; the server MUST ignore the command if `position_ms` is outside the range 0 to `seek_max_ms`
- `'seek_relative'` - seek by an offset from the current position. The client MUST include `offset_ms`; the server applies it on a best-effort basis and MUST clamp the result to the seekable range

**Setting group volume:** When setting group volume via the `'volume'` command, the server MUST apply the following algorithm to the players in the group that support the `'volume'` command, preserving relative volume levels while achieving the requested volume as closely as player boundaries allow. Players without volume support are excluded and receive no volume command:

1. Calculate the delta: `delta = requested_volume - current_group_volume` (where current group volume is the unrounded average of their volumes)
2. Apply the delta to each player's volume
3. Clamp any player volumes that exceed boundaries (0-100%)
4. If any players were clamped:
   - Calculate the lost delta: `sum of (proposed_volume - clamped_volume)` for all clamped players
   - Divide the lost delta equally among non-clamped players
   - Repeat steps 1-4 until either:
     - All delta has been successfully applied, or
     - All players are clamped at their volume boundaries

After the loop, the server MUST round each final per-player volume to the nearest integer, with halves rounded down, before sending commands.

The loop only computes the final per-player volumes; once it completes, the server sends each player a single volume command — intermediate values are never sent.

This ensures that when setting group volume to 100%, all players will reach 100% if possible, and the final group volume matches the requested volume as closely as player boundaries and rounding allow.

**Setting group mute:** When setting group mute via the `'mute'` command, the server applies the mute state to each player in the group that supports the `'mute'` command. Group volume changes do not affect any player's `muted` state (see the [`player` role](#player-messages)).

#### <a id="switch-command-cycle"></a><a id="section-16.1.2"></a>16.1.2. Switch command cycle

**Multichannel groups:** The server moves the other available clients it counts as members of this client's [multichannel group](#definitions) together with this client, and applies the rules below to them as one client.

**Previous group priority:** If the client, or a client moved with it, is still in the solo group it was moved to on becoming unavailable (`available: false`) or on sending [`client/leave`](#client--server-clientleave), the `'switch'` command prioritizes rejoining the previous group of this client, or else of a client moved with it.

For clients **with** the `player` role, the cycle includes:
1. Multi-client groups that are currently playing
2. Single-client groups (other players playing alone)
3. A group containing only this client and the clients moved with it

For clients **without** the `player` role, the cycle includes:
1. Multi-client groups that are currently playing
2. Single-client groups (other players playing alone)

### <a id="server--client-serverstate-controller-object"></a><a id="section-16.2"></a>16.2. Server → Client: `server/state` controller object

The `controller` object in [`server/state`](#server--client-serverstate) has this structure:

- `controller`: object
  - `supported_commands`: string[] - subset of: `'play'` | `'pause'` | `'stop'` | `'next'` | `'previous'` | `'volume'` | `'mute'` | `'repeat_off'` | `'repeat_one'` | `'repeat_all'` | `'shuffle'` | `'unshuffle'` | `'switch'` | `'seek'` | `'seek_relative'`. Clients MUST ignore entries they do not recognize
  - `volume`: integer - volume of the whole group, range 0-100
  - `muted`: boolean - mute state of the whole group
  - `repeat`: 'off' | 'one' | 'all' - repeat mode: `'off'` = no repeat, `'one'` = repeat current track, `'all'` = repeat all tracks (in the queue, playlist, etc.)
  - `shuffle`: boolean - shuffle mode enabled/disabled
  - `seek_max_ms?`: integer - maximum absolute position in milliseconds a `'seek'` may target (e.g., the end of the current track), non-negative, required if `'seek'` is in `supported_commands`. The server MUST omit `'seek'` when the seekable range is unknown (e.g., live streams); `'seek_relative'` MAY still be offered

**Reading group volume:** Reported group volume is the average of the volumes of players in the group that support the `'volume'` command, rounded to the nearest integer, with halves rounded up. Players without volume support are excluded from the calculation. If no player in the group supports `'volume'`, group volume is reported as 100 and `'volume'` is dropped from the controller `supported_commands`. A player MAY change its [`supported_commands`](#client--server-clientstate-player-object) mid-session, so the server recomputes both the group volume and the controller `supported_commands` whenever a player's volume support changes.

**Reading group mute:** Group mute is `true` only when all mute-supporting players in the group are muted. Players without mute support are excluded. If some supporting players are muted and others are not, group mute is `false`. If no player in the group supports `'mute'`, group mute is reported as `false` and `'mute'` is dropped from the controller `supported_commands`. The server recomputes group mute and the controller `supported_commands` the same way when a player's mute support changes.

## <a id="metadata-messages"></a><a id="section-17"></a>17. Metadata messages
This section describes messages specific to clients with the `metadata` role, which handle display of track information and playback progress. Metadata clients receive state updates with track details.

### <a id="server--client-serverstate-metadata-object"></a><a id="section-17.1"></a>17.1. Server → Client: `server/state` metadata object

The `metadata` object in [`server/state`](#server--client-serverstate) has this structure:

- `metadata`: object
  - `timestamp`: integer - server clock time in microseconds at which this metadata takes effect, and the point [progress extrapolation](#calculating-current-track-position) runs from. A past or present timestamp describes the currently playing audio; a future timestamp schedules the update (see [Scheduled metadata updates](#scheduled-metadata-updates))
  - `title?`: string - track title. MUST be at most 255 bytes in UTF-8
  - `artist?`: string - primary artist(s). MUST be at most 255 bytes in UTF-8
  - `album_artist?`: string - album artist(s). MUST be at most 255 bytes in UTF-8
  - `album?`: string - name of the album or release that this track belongs to. MUST be at most 255 bytes in UTF-8
  - `year?`: integer - release year (e.g., 2024), non-negative
  - `track?`: integer - track number on the album, at least 1, absent when unknown or not applicable
  - `progress?`: object - playback progress information. Omitting it clears the client's position, so include it in every `metadata` state that has a position to report. The server MUST send a new `metadata` state whenever playback state changes (play, pause, resume, seek, playback speed change), unless the [`server/state`](#server--client-serverstate) exception for scheduled updates applies
    - `track_progress`: integer - playback position in milliseconds since start of track, non-negative, measured at `timestamp`
    - `track_duration`: integer - total track length in milliseconds, non-negative, 0 for unlimited/unknown duration (e.g., live radio streams)
    - `playback_speed`: integer - playback speed multiplier * 1000 (e.g., 1000 = normal speed, 1500 = 1.5x speed, 500 = 0.5x speed, 0 = paused), non-negative

`title`, `artist`, `album_artist`, and `album` are [plain text](#definitions).

#### <a id="scheduled-metadata-updates"></a><a id="section-17.1.1"></a>17.1.1. Scheduled metadata updates

A `metadata` object whose `timestamp` is in the future is a scheduled update: state that takes effect at that time (for example, the next track's metadata timed to the audible track change).

Clients keep a **current state** plus at most one **pending update**. The current state is the most recently applied `metadata` object and is what the client displays. The client immediately applies the first `metadata` object after the role is added or re-added to `active_roles`. Any other message whose `timestamp`, translated to the local clock via the [time filter](#clock-synchronization) (current best estimate, no waiting for convergence), is still in the future becomes the pending update, replacing any held one, and is applied when that moment is reached. A message whose translated timestamp is in the past or present is applied immediately and discards any held pending update. Clients MAY show the pending update early (e.g., a coming-up display for the next track).

##### <a id="server-rules-for-scheduled-metadata"></a><a id="section-17.1.1.1"></a>17.1.1.1. Server rules for scheduled metadata

Servers SHOULD NOT send a scheduled update more than 20 seconds before its `timestamp`.

To cancel a scheduled update, resend the current state with a past or present `timestamp`. A new future-timestamped message replaces the scheduled update rather than queueing behind it; to show two updates in sequence, send the second only after the first's timestamp has passed on the server's clock.

#### <a id="calculating-current-track-position"></a><a id="section-17.1.2"></a>17.1.2. Calculating current track position

Clients can calculate the current track position at any time using the `timestamp` and `progress` values from the current metadata state, never from a pending scheduled update (see [Scheduled metadata updates](#scheduled-metadata-updates)):

```python
calculated_progress = metadata.progress.track_progress + (current_time - metadata.timestamp) * metadata.progress.playback_speed / 1000000

if metadata.progress.track_duration != 0:
    current_track_progress_ms = max(min(calculated_progress, metadata.progress.track_duration), 0)
else:
    current_track_progress_ms = max(calculated_progress, 0)
```

Obtain `current_time` in server-clock microseconds by inverting the [time filter](#clock-synchronization)'s server-to-local mapping.

## <a id="artwork-messages"></a><a id="section-18"></a>18. Artwork messages
This section describes messages specific to clients with the `artwork` role, which handle display of artwork images. Artwork clients receive images in their preferred format and resolution.

**Channels:** Artwork clients can support 1-4 independent channels, allowing them to display multiple related images. For example, a device could display album artwork on one channel while simultaneously showing artist photos or background images on other channels. Each channel operates independently with its own format, resolution, and source type (album or artist artwork).

### <a id="client--server-clientstate-artwork-object"></a><a id="section-18.1"></a>18.1. Client → Server: `client/state` artwork object

The `artwork` object in [`client/state`](#client--server-clientstate) has this structure:

- `artwork`: object
  - `channels`: object[] - configuration the client wants for each artwork channel, array index is the channel number
    - `source`: 'album' | 'artist' | 'none' - artwork source type
    - `format?`: 'jpeg' | 'png' - image format identifier, required if `source` is not `'none'`
    - `width?`: integer - requested width in pixels of the delivered image, at least 1, required if `source` is not `'none'`
    - `height?`: integer - requested height in pixels of the delivered image, at least 1, required if `source` is not `'none'`

The `channels` array is positional from channel 0 (length 1-4). A channel index the array does not cover is `source: 'none'`, so a client MAY truncate the array after its last active channel, keeping at least one entry.

**Note:** Clients can use 1-4 independent artwork channels depending on their display capabilities. Channel 0 uses binary message type 8, channel 1 uses type 9, etc.

Servers MUST support `'jpeg'` and `'png'`. A `'jpeg'` image MUST be a baseline JPEG in YCbCr. A `'png'` image MUST NOT be interlaced and MUST NOT use more than 8 bits per channel.

Servers MUST support channels up to 512 pixels in both `width` and `height`. For a channel larger than it supports, the server uses the largest size it supports with the declared aspect ratio, rounded to whole pixels and at least 1 pixel per side.

The server MUST deliver each image at exactly the `width` by `height` its [`stream/start`](#server--client-streamstart) announces for the channel. It MUST scale the source image to fit within those dimensions preserving its aspect ratio, MUST pad the remaining area with black, and MUST NOT crop the image.

When a channel's stream configuration changes while an `artwork` stream is active, the server responds with a [`stream/start`](#server--client-streamstart) carrying the new configuration, followed by immediate artwork updates through binary messages for the channels whose configuration changed and whose new `source` is not `'none'`.

**None source:** If a channel has `source` set to `'none'`, the server will not send any artwork data for that channel. This allows clients to disable and enable specific channels on the fly without needing to re-establish the WebSocket connection (useful for dynamic display layouts).

### <a id="server--client-streamstart-artwork-object"></a><a id="section-18.2"></a>18.2. Server → Client: `stream/start` artwork object

The `artwork` object in [`stream/start`](#server--client-streamstart) has this structure:

- `artwork`: object
  - `channels`: object[] - configuration for each artwork channel, array index is the channel number
    - `source`: 'album' | 'artist' | 'none' - artwork source type
    - `format?`: 'jpeg' | 'png' - format of the encoded image, required if `source` is not `'none'`
    - `width?`: integer - width in pixels of the encoded image, at least 1, required if `source` is not `'none'`
    - `height?`: integer - height in pixels of the encoded image, at least 1, required if `source` is not `'none'`

The `channels` array is positional from channel 0 and never longer than 4. A channel the array does not cover, or whose `source` is `'none'`, is not streamed; the server SHOULD truncate the array after the last streamed channel.

Each channel's configuration MUST match the channel's current [`client/state`](#client--server-clientstate-artwork-object) artwork declaration, a channel the state array does not cover counting as `source: 'none'`. For a channel larger than the server supports, `width` and `height` are instead the smaller size the server uses.

**Late join:** After an artwork `stream/start` (initial or after a reconnection), the server SHOULD promptly send the current image for each channel whose `source` is not `'none'`, so a client joining mid-track does not stay blank until the next track change. If an image is also scheduled ahead for the channel, the server sends the current image first, then re-sends the scheduled one (in the other order, the current image would discard the schedule).

### <a id="server--client-artwork-binary"></a><a id="section-18.3"></a>18.3. Server → Client: Artwork (binary)

Servers MUST NOT send artwork messages outside an active artwork stream.

During an active stream, unavailable clients SHOULD discard otherwise valid image data and MUST NOT close solely for its arrival.

During an active stream, clients discarding image data MUST still process announces and cancels and count each part's `data` bytes toward `total_size`.

An image is transferred as an announce followed by the parts of the encoded image, all on its channel. The announce carries the image's total size and no image data.

**Wire format:**

- Announce: `[type][flags][timestamp][total_size]`
- Part: `[type][flags][data]`
- Cancel: `[type][flags]`

**Fields:**

- `type` (byte 0): uint8, range 8-11 - corresponds to artwork channel 0-3 respectively
- `flags` (byte 1): uint8 - bit 0 is set on a cancel message (defined below) and bit 1 on an announce message; a part sets neither. Bits 2-7 are reserved and MUST be zero
- `timestamp` (announce, bytes 2-9): big-endian int64 - server clock time in microseconds when the image should be displayed by the device
- `total_size` (announce, bytes 10-13): big-endian uint32 - size in bytes of the encoded image
- `data` (part, rest of bytes): the next bytes of the encoded image

The concatenated `data` of all parts is the encoded image; the transfer is complete when the received data reaches `total_size`. An announce with `total_size` `0` completes immediately, with no parts. An artwork message MUST NOT exceed 65519 bytes, so that it fits in a single Noise transport message without [fragmentation](#fragmentation).

A client MAY discard an image whose `total_size` exceeds a limit it chooses. The limit SHOULD be large enough that no valid image it can receive exceeds it.

At most one image transfer is in flight at a time across all of the role's channels: a transfer is in flight from its announce until it completes or its partly received image is discarded. The server MUST NOT announce an image, on any channel, while a transfer is in flight; to replace an image still in flight, it cancels that transfer first. The server MUST cancel an in-flight transfer before sending an artwork [`stream/end`](#server--client-streamend) or a [`stream/start`](#server--client-streamstart) that changes that transfer's channel configuration. Any other messages MAY be sent between the messages of a transfer.

A server SHOULD pace a transfer's parts instead of sending them back to back. Artwork is not time critical, so spreading the parts out keeps a large image from delaying the other roles the connection carries, such as `player@v1` audio chunks.

The timestamp indicates when this artwork should be displayed. Per channel, clients keep the **current image**, which is always what the channel shows, plus at most one **pending image**: the most recently announced image, from its announce until it becomes current. An announce discards that channel's pending image. The pending image becomes current once its transfer is complete and its timestamp, translated to the local clock via the [time filter](#clock-synchronization) (current best estimate, no waiting for convergence), has been reached; artwork is never dropped for lateness. Clients MAY ease into a complete pending image around its timestamp (e.g., a cross-fade) or show it early (e.g., a coming-up display). On [`stream/end`](#server--client-streamend) for the `artwork` role, clients MUST clear the current image and discard any pending image, so the channel no longer displays artwork. A [`stream/start`](#server--client-streamstart) that changes a channel's configuration likewise discards that channel's pending image, and the server re-sends the image if it still applies.

**Clearing artwork:** To clear the currently displayed artwork on a specific channel, the server sends an empty image for that channel: an announce with `total_size` `0`. An empty image follows the same rules as any other image: a future timestamp schedules the clear. Before a [`stream/start`](#server--client-streamstart) stops streaming a channel by setting its `source` to `'none'` or omitting it from `channels`, the server MUST clear that channel this way, using a past or present timestamp.

On receiving that `stream/start`, the client MUST immediately clear that channel's current image.

**Cancel message:** A message consisting of only the `type` and `flags` bytes, with bit 0 set. It discards the channel's pending image, taking effect immediately; the current image is unaffected.

**Malformed messages** are protocol errors: the client MUST close the connection. They are: a message shorter than 2 bytes or exceeding the size cap above, an announce whose length is not 14 bytes, a cancel message longer than 2 bytes, a nonzero reserved flag bit, and a message with bit 0 and bit 1 both set.

**Malformed sequences within an active artwork stream** also require the client to close the connection: an announce received while a transfer is in flight, a part received with no transfer in flight or on a channel other than the in-flight transfer's, and a part whose `data` would extend past `total_size`.

#### <a id="server-rules-for-scheduled-artwork"></a><a id="section-18.3.1"></a>18.3.1. Server rules for scheduled artwork

Servers SHOULD NOT send a scheduled image announce message more than 20 seconds before its timestamp.

To cancel a scheduled image, send a cancel message. A new future-timestamped image replaces the scheduled image rather than queueing behind it; to show two images in sequence, send the second only after the first's timestamp has passed on the server's clock.

## <a id="visualizer-messages"></a><a id="section-19"></a>19. Visualizer messages
This section describes messages specific to clients with the `visualizer` role, which create visual representations of the audio being played. Visualizer clients receive audio analysis data computed from the audio currently playing in the group, without any player's volume or mute applied.

Each visualizer binary message carries exactly one frame. The server emits messages in non-decreasing timestamp order so clients can process them in arrival order. Types the server cannot stream are silently omitted from the set echoed in [`stream/start`](#server--client-streamstart-visualizer-object). `'beat'` and `'peak'` are event-driven; all other types are periodic. `rate_max` applies only to periodic types.

Timestamps MAY decrease only after [`stream/clear`](#server--client-streamclear-visualizer) or when starting a new stream. Updating an existing stream with `stream/start` does not allow timestamps to decrease.

**`'beat'` vs `'peak'`:** `'beat'` is a musical pulse derived from tempo/beat tracking, landing on the rhythmic grid with downbeats marking bar starts. Accurate beat detection often relies on offline analysis (e.g., neural beat trackers); servers without such analysis omit the type. `'peak'` is an energy onset detected live from the audio stream and fires on any transient (drum hits, cymbal crashes, attacks), independent of the rhythmic grid. A `'beat'` and a `'peak'` can fire on the same hit, or a `'peak'` can fire mid-bar with no `'beat'`.

### <a id="client--server-clienthello-visualizerv1-support-object"></a><a id="section-19.1"></a>19.1. Client → Server: `client/hello` visualizer@v1 support object

The `visualizer@v1_support` object in [`client/hello`](#client--server-clienthello) has this structure:

- `visualizer@v1_support`: object
  - `buffer_capacity`: integer - max total size in bytes of buffered visualizer binary messages, greater than 0, counting only each reassembled message's type byte, timestamp, and data

The server MUST NOT send a message if its size plus the total size of previously sent visualizer messages with future timestamps on the server's clock would exceed `buffer_capacity`. Sending a visualizer `stream/clear` without `from_timestamp` or a `stream/end` resets this count. A `stream/clear` with `from_timestamp` removes only the messages it discards. An in-place `stream/start` does not.

The requested data types, frame-rate cap, and spectrum configuration are dynamic and reported in the [`client/state`](#client--server-clientstate-visualizer-object) visualizer object.

### <a id="client--server-clientstate-visualizer-object"></a><a id="section-19.2"></a>19.2. Client → Server: `client/state` visualizer object

The `visualizer` object in [`client/state`](#client--server-clientstate) has this structure:

- `visualizer`: object
  - `types`: string[] - visualization data types requested by the client: `'beat'`, `'loudness'`, `'f_peak'`, `'peak'`, `'spectrum'`. MAY be empty to request no visualization data. Servers MUST ignore types they do not recognize
  - `rate_max`: integer - maximum periodic visualization frames per second per type (applies independently to `'loudness'`, `'f_peak'`, `'spectrum'`), greater than 0. Does not apply to `'beat'` or `'peak'` events
  - `spectrum?`: object - spectrum configuration, required if `types` includes `'spectrum'`
    - `n_disp_bins`: integer - number of display bins (i.e., bars on a graphical equalizer), at least 1
    - `scale`: 'mel' | 'log' | 'lin' - mapping from FFT frequencies to display bins. `'mel'` uses the HTK mel formula (`m = 2595 * log10(1 + f/700)`), `'log'` uses base-10 logarithm of frequency, `'lin'` uses linear frequency spacing
    - `f_min`: integer - lowest frequency in Hz to bin, non-negative
    - `f_max`: integer - highest frequency in Hz to bin

When this configuration changes while a `visualizer` stream is active, the server re-derives the stream configuration and sends a [`stream/start`](#server--client-streamstart) if it changed; with no active stream, the configuration applies to the next stream the server starts.

A `visualizer` object whose `types` include `'spectrum'` without a `spectrum` object is a protocol error: the server MUST close the connection. So is a `spectrum` object with `f_min` at or above `f_max`.

### <a id="server--client-streamstart-visualizer-object"></a><a id="section-19.3"></a>19.3. Server → Client: `stream/start` visualizer object

The `visualizer` object in [`stream/start`](#server--client-streamstart) has this structure:

- `visualizer`: object
  - `types`: string[] - visualization data types the server will stream. MUST be a subset of the types the client requested in its current [`client/state`](#client--server-clientstate-visualizer-object)
  - `rate_max`: integer - periodic frames per second per type the server will emit, greater than 0. MUST NOT exceed the client's requested `rate_max`
  - `tracks_downbeats?`: boolean - required if `types` includes `'beat'`, absent otherwise. True if the server's beat tracker also identifies bar starts (downbeats). When false, the downbeat flag on `'beat'` messages is always 0
  - `spectrum?`: object - spectrum configuration, required if `types` includes `'spectrum'`, absent otherwise. MUST match the client's current requested configuration
    - `n_disp_bins`: integer - number of display bins
    - `scale`: 'mel' | 'log' | 'lin' - mapping from FFT frequencies to display bins
    - `f_min`: integer - lowest frequency in Hz
    - `f_max`: integer - highest frequency in Hz

When the `visualizer` object updates an active stream, frames sent before this message use the previous configuration and frames sent after it use the new configuration. Clients MUST keep buffered frames and interpret each frame under the configuration in effect when it was received.

### <a id="server--client-streamclear-visualizer"></a><a id="section-19.4"></a>19.4. Server → Client: `stream/clear` visualizer

When [`stream/clear`](#server--client-streamclear) includes the `visualizer` role, clients MUST clear all buffered visualization data and continue with data received after this message.

When the message carries `from_timestamp`, clients MUST instead discard only the buffered messages whose timestamp is at or after `from_timestamp`, keep the earlier ones, and continue with data received after this message. Discarded messages count as never sent. Until the server next clears or ends the `visualizer` stream, it MUST NOT send visualization messages with a timestamp earlier than `from_timestamp`.

### <a id="server--client-visualization-data-binary"></a><a id="section-19.5"></a>19.5. Server → Client: Visualization data (binary)

Servers MUST NOT send visualization messages outside an active visualizer stream. While the group's [`playback_state`](#server--client-groupupdate) is `'stopped'`, the server MUST NOT send visualization messages.

During an active stream, unavailable clients SHOULD discard otherwise valid visualization data and MUST NOT close solely for its arrival.

Each visualization `type` has its own binary message type. Every message carries exactly one frame of `[timestamp:8][data]`:

- Byte 0: message type (uint8, one of the types listed below)
- Bytes 1-8: timestamp (big-endian int64) - server clock time in microseconds when this data should be displayed, which is when the audio it describes plays. A value computed over a window of audio describes the middle of that window. Clients MUST translate this server timestamp to their local clock using the [time filter](#clock-synchronization)
- Rest of bytes: data, layout per type below; all `uint16` fields are big-endian

A visualization message shorter than 9 bytes is a protocol error: the client MUST close the connection.

Data whose timestamp is already in the past on arrival is dropped; stale visualization frames are never rendered.

`'loudness'`, `'spectrum'` bins, and the `'f_peak'` amplitude use the full `uint16` range 0-65535, where 0 = silence and 65535 = full scale. Values are dB-scaled: -60 dB → 0, 0 dB → 65535, mapped linearly across that range, and levels outside it are clamped. 0 dB is the RMS level of a full-scale square wave, so a full-scale 1 kHz sine wave has a `'loudness'` of about -3 dB. `'loudness'` uses only the K-weighting filter and the -0.691 dB offset of ITU-R BS.1770, and `'f_peak'` is A-weighted as defined in IEC 61672-1. `'spectrum'` bins are not weighted.

Servers MUST average the power of the audio channels rather than their samples. Servers SHOULD NOT smooth a value with the values of other windows of audio.

Message types `21`, `22`, and `23` are reserved for future visualizer types within the role's 16-23 allocation and MUST NOT be used by implementations.

#### <a id="loudness--message-type-16"></a><a id="section-19.5.1"></a>19.5.1. `loudness` — message type `16`

- 2 bytes: `uint16` value

Overall K-weighted loudness in dB (see scaling above). Servers SHOULD measure it over about 40 ms of audio, or over `1 / rate_max` seconds when that is longer, with `rate_max` from [`stream/start`](#server--client-streamstart-visualizer-object).

#### <a id="beat--message-type-17"></a><a id="section-19.5.2"></a>19.5.2. `beat` — message type `17`

- 1 byte: `uint8` flags. Bit 0 = downbeat (bar start). Bits 1-7 reserved, MUST be set to zero by the server, ignored by the client

Musical beat event. Bit 0 is only meaningful when [`stream/start`](#server--client-streamstart-visualizer-object) sets `tracks_downbeats: true`; otherwise it is always 0.

#### <a id="f_peak--message-type-18"></a><a id="section-19.5.3"></a>19.5.3. `f_peak` — message type `18`

- 2 bytes: `uint16` freq - dominant frequency in Hz (0 = no peak detected, amp MUST also be 0)
- 2 bytes: `uint16` amp - amplitude (see scaling above)

Tracks the dominant FFT bin after A-weighting, which is not always the fundamental: strong harmonics can dominate, so do not treat `'f_peak'` as the musical note being played. A-weighting lowers bass, so `'f_peak'` favors mid-range frequencies over bass with more energy. Servers SHOULD compute `'f_peak'` over about 40 ms of audio.

#### <a id="spectrum--message-type-19"></a><a id="section-19.5.4"></a>19.5.4. `spectrum` — message type `19`

- 2*n bytes: `uint16[n]` bins from low to high frequency. `n` = `n_disp_bins` in [`stream/start`](#server--client-streamstart-visualizer-object)

Magnitude per display bin (see scaling above). Servers MAY impose an implementation-defined upper bound of at least 256 on `n_disp_bins` to keep per-frame size sensible. When the requested `n_disp_bins` exceeds the bound, the server leaves `'spectrum'` out of `types` in [`stream/start`](#server--client-streamstart-visualizer-object).

Bin edge `i`, for `i` from 0 to `n_disp_bins`, is the frequency `f` where `s(f) = s(f_min) + i * (s(f_max) - s(f_min)) / n_disp_bins`, with `s` the `scale` mapping from [`client/state`](#client--server-clientstate-visualizer-object). For `'log'`, an `f_min` below 1 Hz counts as 1 Hz. Display bin `i` covers frequencies from edge `i` up to, but not including, edge `i + 1`. A bin entirely above half the sample rate the server analyzes at reads 0.

Servers SHOULD compute the bins over about 40 ms of audio. Each bin MUST sum the power in its range rather than average it. An FFT bin spans half the FFT bin spacing on either side of its frequency. Servers SHOULD split the power of each FFT bin between the display bins it overlaps, in proportion to the overlap in Hz.

#### <a id="peak--message-type-20"></a><a id="section-19.5.5"></a>19.5.5. `peak` — message type `20`

- 1 byte: `uint8` strength

Energy onset event. Fires on any transient (drum hits, cymbal crashes, attacks), independent of musical timing. `strength` 0-255 lets clients scale flash intensity.

Servers SHOULD check for an onset at least every 20 ms, as follows:

1. Measure the energy of about 40 ms of audio, without weighting.
2. Take the rise: how far that energy is above its average over about the preceding 300 ms, in dB.
3. Send a `'peak'` when the rise passes about 2 dB, but not within about 80 ms of the previous `'peak'`.
4. Set `strength` from the ratio of that energy to its average: 1 at a ratio of about 1.6 (about 2 dB), growing linearly with the ratio to 255 at about 7.6 (about 9 dB).

## <a id="color-messages"></a><a id="section-20"></a>20. Color messages
This section describes messages specific to clients with the `color` role, which receive colors derived from the current audio. Colors may be extracted from album artwork, provided by the music source, or manually programmed by the server.

### <a id="server--client-serverstate-color-object"></a><a id="section-20.1"></a>20.1. Server → Client: `server/state` color object

The `color` object in [`server/state`](#server--client-serverstate) has this structure:

- `color`: object
  - `timestamp`: integer - server clock time in microseconds at which these colors take effect. A past or present timestamp describes the currently playing audio; a future timestamp schedules the update (see [Scheduled color updates](#scheduled-color-updates))
  - `background_dark?`: integer[] - background color suitable for dark mode as `[R, G, B]` with values in the range 0-255. The server MUST ensure a minimum WCAG contrast ratio of 4.5:1 with white text and with `on_dark` (if also present)
  - `background_light?`: integer[] - background color suitable for light mode as `[R, G, B]` with values in the range 0-255. The server MUST ensure a minimum WCAG contrast ratio of 4.5:1 with black text and with `on_light` (if also present)
  - `primary?`: integer[] - the dominant color, as `[R, G, B]` with values in the range 0-255. Not adjusted for contrast
  - `accent?`: integer[] - a secondary or complementary color, as `[R, G, B]` with values in the range 0-255. Not adjusted for contrast
  - `on_dark?`: integer[] - a light color suitable for use on dark backgrounds, as `[R, G, B]` with values in the range 0-255. The server MUST ensure a minimum WCAG contrast ratio of 4.5:1 with `background_dark` (if also present) and with black text, so it can also serve as an alternative light background
  - `on_light?`: integer[] - a dark color suitable for use on light backgrounds, as `[R, G, B]` with values in the range 0-255. The server MUST ensure a minimum WCAG contrast ratio of 4.5:1 with `background_light` (if also present) and with white text, so it can also serve as an alternative dark background

#### <a id="scheduled-color-updates"></a><a id="section-20.1.1"></a>20.1.1. Scheduled color updates

A `color` object whose `timestamp` is in the future is a scheduled update: state that takes effect at that time (for example, the next track's colors timed to the audible track change).

Clients keep a **current state** plus at most one **pending update**. The current state is the most recently applied `color` object and is what the client renders from. The client immediately applies the first `color` object after the role is added or re-added to `active_roles`. Any other message whose `timestamp`, translated to the local clock via the [time filter](#clock-synchronization) (current best estimate, no waiting for convergence), is still in the future becomes the pending update, replacing any held one, and is applied when that moment is reached. A message whose translated timestamp is in the past or present is applied immediately and discards any held pending update. Clients MAY ease into the pending update around its timestamp (e.g., a color blend).

##### <a id="server-rules-for-scheduled-colors"></a><a id="section-20.1.1.1"></a>20.1.1.1. Server rules for scheduled colors

Servers SHOULD NOT send a scheduled update more than 20 seconds before its `timestamp`.

To cancel a scheduled update, resend the current state with a past or present `timestamp`. A new future-timestamped message replaces the scheduled update rather than queueing behind it; to show two updates in sequence, send the second only after the first's timestamp has passed on the server's clock.
