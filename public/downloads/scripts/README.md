# Astrophotography scripts

These are the scripts behind the photographs by Joydeep Mitra at https://pixeljoy1.github.io/astro/
They were written for the DWARF 3 smart telescope and run on a Mac.

## You need
- Siril 1.4.5: https://siril.org
- StarNet2, the command line version. Tell the scripts where it is:
  export STARNET=/path/to/starnet2
- Python 3 with numpy and Pillow: pip3 install numpy pillow

## Before you start
- Keep every file in this folder together. Some scripts use each other.
- Work on copies. The scripts are written to only read your frames, but keep a backup anyway.
- run_narrowband.sh expects one folder per target, with LIGHTS_ and DARKS_ inside it.
  export DWARF_ROOT=/path/to/your/targets
  Without --run it only shows what it would do.
- The numbers in the instructions were chosen for one picture. Use them as a starting point.

## The files
- make_galaxy.sh: Galaxy stack to one clean, colour-balanced file
- bg_model.py: Measures the sky glow and subtracts it
- nr_chroma.py: Smooths colour noise, keeps the brightness
- colour_cal.py: Makes the average star white
- despike.py: Softens diffraction spikes, an option of make_galaxy.sh
- run_narrowband.sh: Splits Duo-Band frames into hydrogen and oxygen, then stacks both
- make_run_info.py: Writes the notes for each stack, used by run_narrowband.sh
- make_palette.sh: Mixes hydrogen and oxygen into gold and blue, HOO or Foraxx
- make_starless.sh: Takes the stars off, lifts the nebula, puts them back
- make_sho.py: Hubble-style colours, and the helper code other scripts need
- rosette_hoo.py: Natural HOO
- rosette_foraxx.py: Dynamic Foraxx
- remove_trail.py: Removes a straight satellite trail
- m45_stretch.py: Lifts faint dust without lifting noise
- m45_star_normalize.py: Shrinks the glow of field stars
- m45_unstretch.py: Reverses a stretch
- cal_handoff.py: Colours a hydrogen nebula by its brightness
- dwarf_stack.ssf: Plain Siril script: register and stack calibrated frames
- gaia_match.py: Matches a star layer to Gaia and gives every star a distance
- horse_combine.py: Joins two stacks of the same target, weighted by exposure
- horse_look.py: Crimson ridge, peach Flame and soft blue for the Horsehead
- horse_finish.py: Puts the stars back and enlarges, with optional detail
- tadpole_look.py: Gold shell and azure heart for the Tadpoles
- tadpole_final.py: Depth, real detail and painted filaments for the Tadpoles
- m42_defg.py: Replaces haze along the bottom edge of the Orion stack with matched sky
- m42_natural.py: Neutral sky and natural colour for Orion
- m42_push.py: Lifts inner detail and colour that are already in the stack
- m42_cover.py: Portrait crop and enlargement for Orion, with optional drawn dust
- m42_wide.py: The full-width Orion, with a drawn dust backdrop
