#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------
CC=gcc
LDFLAGS=-lhwloc
CFLAGS=-O3
EXEC=bindings-gen

all: $(EXEC)

$(EXEC): main.c
	$(CC) $(CFLAGS) $^ $(LDFLAGS) -o $@

clean:
	rm -rf $(EXEC)
