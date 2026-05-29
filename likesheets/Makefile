# Build LikeSheets.oxt (no LibreOffice compile required).
EXTENSION_NAME = LikeSheets
VERSION = 1.0.31
OXT = $(EXTENSION_NAME)-$(VERSION).oxt

FILES = \
	META-INF/manifest.xml \
	description.xml \
	LikeSheets.py \
	registry/Settings.xcu \
	registry/Accelerators.xcu \
	registry/Jobs.xcu \
	pkg-description/pkg-description.en \
	registration/license.txt

.PHONY: all clean

all: $(OXT)

$(OXT): $(FILES)
	rm -f $@
	zip -qr $@ $(FILES)

clean:
	rm -f $(OXT)
