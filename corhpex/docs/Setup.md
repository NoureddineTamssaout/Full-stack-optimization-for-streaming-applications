<!--
-----------------------------------------------------------------------------
 Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
 See the top-level LICENSE file for details.
-----------------------------------------------------------------------------
-->
# Setup

We recommand adding CORHPEX as a submodule of you project:

``` sh
git submodule add <url>
```

Then you need to compile the thread binding generator:

``` sh
cd corhpex/thread-binding-generator && make
```

Finally, create python virtual environement with the required packages:

``` sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```
