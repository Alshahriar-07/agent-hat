# AgentHat --- Asset Usage Guide

This document explains the purpose of each logo asset and where it
should be used.

## Asset overview

  -----------------------------------------------------------------------
  File                    Purpose                 Where to use it
  ----------------------- ----------------------- -----------------------
  `appicon.ico`           Windows application     Set this as the icon
                          icon in ICO format.     for the Windows `.exe`,
                                                  installer, and desktop
                                                  shortcut.

  `appicon.png`           App icon in PNG format, Use for app listings,
                          with the black          store/package metadata,
                          rounded-square tile.    documentation, and
                                                  platforms that require
                                                  a PNG app icon.

  `banner.jpeg`           Wide AgentHat brand     Use at the very top of
                          banner.                 the GitHub `README.md`
                                                  as the project header
                                                  image.

  `favicon.ico`           Website favicon.        Use as the browser-tab
                                                  icon for the AgentHat
                                                  website or web
                                                  dashboard.

  `icon.png`              Standalone logo symbol  Use inside the app UI,
                          with a transparent      navigation, compact
                          background.             brand placements, and
                                                  anywhere the symbol is
                                                  needed without the tile
                                                  or wordmark.
  -----------------------------------------------------------------------

## README banner

Place the banner at the beginning of the repository's `README.md`,
before the project title or introduction:

``` md
<p align="center">
  <img src="banner.jpeg" alt="AgentHat" width="100%">
</p>
```

If the assets are stored in a folder such as `assets/`, update the path:

``` md
<p align="center">
  <img src="assets/banner.jpeg" alt="AgentHat" width="100%">
</p>
```

## Suggested project structure

Keep the original filenames so the references remain easy to understand:

``` text
project-root/
├── assets/
│   ├── appicon.ico
│   ├── appicon.png
│   ├── banner.jpeg
│   ├── favicon.ico
│   └── icon.png
├── README.md
└── ...
```

If the files are kept in the repository root instead, use the filenames
directly in configuration and documentation.

## Quick implementation notes

-   **Windows app:** use `appicon.ico` for the executable and installer
    icon.
-   **Web app:** use `favicon.ico` for the browser favicon. Use
    `icon.png` when the UI needs the standalone symbol.
-   **GitHub repository:** show `banner.jpeg` at the top of `README.md`.
-   **App icon previews:** use `appicon.png` where a PNG image is
    required.
-   Keep `icon.png` on transparent backgrounds; do not add another
    background tile unless a specific UI component requires one.
