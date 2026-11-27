CUSTOM INTRO FILES
Settings now has Choose startup sound, Choose transition animation, and Choose transition sound. These open the local drive file picker, validate the file, and copy it into the app's theme folder. Custom intro turns the optional media on/off. Files can also be placed there directly:
  theme/startup.wav       sound while the app fades in
  theme/intro.gif         animation after selecting a server
  theme/transition.wav   sound with that transition
WAV: PCM, mono/stereo, 8/16-bit, 8–48 kHz, maximum 10 seconds and 2 MiB.
GIF: maximum 640×360, 30 frames, 10 seconds and 4 MiB. It is scaled while preserving its proportions. The decoded animation is bounded to protect Xbox memory.
The transition lasts at least as long as the supplied animation/sound, then fades into the library. A or B skips it. Missing/unsupported files use the normal fade. There is no bundled custom sound. Ordinary navigation ticks remain disabled.
Existing optional PNG files remain supported: theme/background.png, fallback-wide.png and fallback-poster.png. The update does not install replacements for your personal files.

