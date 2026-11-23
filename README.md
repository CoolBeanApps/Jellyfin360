# Jellyfin 360

![Development Status](https://img.shields.io/badge/Status-Alpha-orange)
![Platform](https://img.shields.io/badge/Platform-Xbox%20360-green)
![Progress](https://img.shields.io/badge/Development-60%25-yellow)
![Stability](https://img.shields.io/badge/Stability-Unstable-red)

**Your personal media library, brought to the Xbox 360.**

Jellyfin 360 is an unofficial Jellyfin client designed to bring a modern home entertainment experience to modded Xbox 360 consoles.

Built on a heavily modified XBMC framework, Jellyfin 360 transforms the traditional media player interface into something closer to Netflix or Hulu, with a focus on browsing and enjoying your personal movie, television, and music collections.

The application also includes customization options, allowing you to personalize the interface colors and even change the startup animation sound to make the experience your own.

## Development Status

**Current Stage: Alpha | Approximately 60% Complete**

Jellyfin 360 is currently functional but unstable. Much of the application's foundation is in place, although several significant playback issues prevent it from being considered stable.

The project is actively being developed, with the goal of delivering a reliable, customizable Jellyfin experience on the Xbox 360.

### What Works

- Connecting to a Jellyfin media server through the companion bridge application
- Browsing the media library
- Playing certain movies, television episodes, and music
- Playing supported content already listed in Continue Watching
- Customizing elements of the user interface, including colors
- Customizing the startup animation sound
- Navigating a redesigned, entertainment-focused interface

### Known Issues

- **Playback is currently limited primarily to content already listed under Continue Watching.** Starting other movies, episodes, or music tracks may fail.
- The application requires a separate bridge running on the Jellyfin server or another compatible system.
- Direct Jellyfin server login without the bridge is not currently supported.
- Playback reliability and application stability still require improvement.
- Some functionality remains incomplete or inconsistent.

These limitations are a major focus of ongoing development.

## Installation

Jellyfin 360 requires two components to function:

1. **Jellyfin 360 Client:** Runs directly on your modded Xbox 360.
2. **Jellyfin 360 Bridge:** Runs on a compatible server or computer and communicates with your Jellyfin installation.

### Xbox 360 Setup

1. Download the latest available Jellyfin 360 client build.
2. Extract the application files.
3. Copy the application folder to your Xbox 360's internal storage or a USB flash drive.
4. Launch the application using your preferred homebrew launcher.

### Server Setup

1. Download the companion Jellyfin 360 Bridge application.
2. Install and configure the bridge on a compatible server or computer.
3. Ensure the bridge can communicate with your Jellyfin server.
4. Configure Jellyfin 360 to connect through the bridge.

**Important:** The bridge is currently mandatory. Jellyfin 360 cannot connect to an arbitrary Jellyfin server using only your normal account credentials.

For now, this project is best suited for users who operate their own home servers or have permission to install additional applications on the server hosting their media.

## Customization

Jellyfin 360 is designed to feel more like a dedicated home entertainment console than a traditional file browser.

Current customization options include:

- **Interface Colors:** Change supported UI colors to personalize the appearance.
- **Startup Sound:** Replace the startup animation sound with one of your choosing.
- **Entertainment-Focused Layout:** Browse your media through a redesigned interface inspired by modern streaming platforms.

The goal is to give users a media player that feels like their own, rather than a generic application.

## Project Goals

Development is focused on transforming Jellyfin 360 into a reliable, fully functional media center.

Current priorities include:

- Fixing playback for content outside Continue Watching
- Improving movie, television, and music playback
- Improving overall application stability
- Optimizing interface responsiveness
- Expanding customization options
- Improving the bridge setup and connection process
- Exploring ways to reduce or eliminate the need for a companion bridge
- Continuing to refine the modern, streaming-inspired interface

## Requirements

- A compatible modded Xbox 360
- A working Jellyfin media server
- Access to install and run the Jellyfin 360 Bridge
- An active network connection between the Xbox 360 and the bridge
- Storage space for the Xbox 360 application

## Disclaimer

Jellyfin 360 is an unofficial, independently developed application. It is not affiliated with or endorsed by the official Jellyfin project, Microsoft, Netflix, or Hulu.

This software is currently in Alpha development. Expect bugs, playback issues, missing functionality, and occasional instability.

The application is not yet suitable as a replacement for a reliable everyday Jellyfin client, but it is available for anyone interested in experimenting with bringing modern media streaming to older console hardware.

## A Note from the Creator

> This project isn't 100% stable yet, but if you'd like to try it out, you absolutely can. I think it's awesome.
>
> - Christian

Development is ongoing, and the goal is to keep improving the experience until Jellyfin 360 becomes a dependable media player for the Xbox 360.
