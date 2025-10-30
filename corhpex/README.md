<!--
-----------------------------------------------------------------------------
 Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
 See the top-level LICENSE file for details.
-----------------------------------------------------------------------------
-->
# CORHPEX

COmpiler, Runtime and Hardware Parameter EXplorer (CORHPEX), is a framework to explore performance optimization spaces for any application.

## Requirements

You need Python3.13+, sqlite, gcc and hwloc installed.

You also need likwid to access time and performance counters and the user needs the appropriate permissions to the MSR. For more informations on how to setup likwid please see the official documentation.

## Documentation

To build the documentation, you can run the following commend in the `docs` directory:

``` sh
make html
```

## Setup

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
