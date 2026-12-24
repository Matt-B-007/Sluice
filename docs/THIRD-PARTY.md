# Third-party software in Sluice

## The programs' libraries (0.15.0-beta.16; the command line since 0.15.0-beta.17)

Sluice's window (bin/sluice-window) and command line (bin/sluice-cli) are Rust programs built with these libraries (the
command line uses all but Qt and cxx-qt). Qt is not part of it: it is loaded from
your system, as any Qt program's is.

| Library | What it does in Sluice | License |
|---|---|---|
| Qt 6 (Qt Quick, Qt Widgets; from your system) | draws the window, the tray icon | LGPL-3.0 (dynamically linked) |
| cxx, cxx-qt, cxx-qt-lib | lets the Rust program and Qt talk | MIT or Apache-2.0 |
| ureq, rustls, ring, url | fetches the list of releases and an update from GitHub over https | MIT or Apache-2.0; ring: Apache-2.0 and ISC |
| webpki-roots | the certificate authorities https is checked against (Mozilla's list) | CDLA-Permissive-2.0 or MPL-2.0 |
| zip, flate2, miniz_oxide | unpacks a downloaded release | MIT or Apache-2.0 |
| serde_json, base64, libc | JSON, the WebSocket key for OBS, the system's calls | MIT or Apache-2.0 |

Fonts Sluice carries (sluice/data/fonts), made by `tools/make-fonts.py` from their makers' files. Each has a name of its own,
so a copy installed on the computer is never mixed in: Inter is called "Sluice Sans", cut down to the letters of European
languages and with every number the same width; IBM Plex Mono is "Sluice Mono", its glyphs unchanged, since its licence
reserves the name "Plex" for the unchanged font; "Sluice Icons" holds 54 of Lucide's icons as letters. Each one's licence is
beside it.

| Font | Used for | License |
|---|---|---|
| Inter 4.1 (Regular, Medium, SemiBold) | all words and numbers | SIL Open Font License 1.1 |
| Lucide 1.96 (54 icons) | the icons | ISC (some of its icons come from Feather, MIT) |
| IBM Plex Mono (Regular) | the bug report's text | SIL Open Font License 1.1 (Reserved Font Name "Plex") |

Both include Sluice's audio engine and service (sluice_dsp, below).


## nnnoiseless (the Noise Reducer's "AI" kind)

Sluice's audio engine includes [nnnoiseless](https://github.com/jneem/nnnoiseless), a Rust port of Xiph's RNNoise, and
the RNNoise model that comes with it. It is distributed under the BSD 3-Clause license below.

```
Copyright (c) 2020, Joe Neeman
Copyright (c) 2017, Mozilla
Copyright (c) 2007-2017, Jean-Marc Valin
Copyright (c) 2005-2017, Xiph.Org Foundation
Copyright (c) 2003-2004, Mark Borgerding

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:

- Redistributions of source code must retain the above copyright
notice, this list of conditions and the following disclaimer.

- Redistributions in binary form must reproduce the above copyright
notice, this list of conditions and the following disclaimer in the
documentation and/or other materials provided with the distribution.

- Neither the name of the Xiph.Org Foundation nor the names of its
contributors may be used to endorse or promote products derived from
this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
``AS IS'' AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED.  IN NO EVENT SHALL THE FOUNDATION
OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## The service's libraries (0.15.0-beta.15)

Sluice's service (its settings, control socket, app routing, update checks, report clean-up, controllers and OBS
connection, in the audio engine since 0.15.0-beta.15) is built with these Rust libraries:

| Library | What it does in Sluice | License |
|---|---|---|
| serde_json (with indexmap) | reads and writes JSON: settings, requests, GitHub's list of releases | MIT or Apache-2.0 |
| ed25519-dalek, curve25519-dalek | checks the minisign signature on an update | BSD 3-Clause (below) |
| blake2, sha2, sha1, base64 | the hashes and encodings of minisign, SHA-256 checksums and the WebSocket handshake | MIT or Apache-2.0 |
| regex, fancy-regex | the bug report's clean-up | MIT or Apache-2.0; MIT (below) |
| libc | asks the system who is at the other end of the control socket | MIT or Apache-2.0 |

The MIT and Apache-2.0 texts are the standard ones (each library's own copy is in its source on crates.io). The two
libraries whose license asks for their notice to be carried with the program:

ed25519-dalek and curve25519-dalek:

```
Copyright (c) 2016-2021 isis agora lovecruft. All rights reserved.
Copyright (c) 2016-2021 Henry de Valence. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

1. Redistributions of source code must retain the above copyright
notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright
notice, this list of conditions and the following disclaimer in the
documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its
contributors may be used to endorse or promote products derived from
this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED
TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A
PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED
TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE. 

========================================================================

Portions of curve25519-dalek were originally derived from Adam Langley's
Go ed25519 implementation, found at <https://github.com/agl/ed25519/>,
under the following licence:

========================================================================

Copyright (c) 2012 The Go Authors. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

   * Redistributions of source code must retain the above copyright
notice, this list of conditions and the following disclaimer.
   * Redistributions in binary form must reproduce the above
copyright notice, this list of conditions and the following disclaimer
in the documentation and/or other materials provided with the
distribution.
   * Neither the name of Google Inc. nor the names of its
contributors may be used to endorse or promote products derived from
this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED
TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A
PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER
OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

fancy-regex:

```
Copyright 2015 The Fancy Regex Authors.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```
