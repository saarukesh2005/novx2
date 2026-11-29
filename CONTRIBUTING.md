# Contributing to NOVX2

Thanks for wanting to help! NOVX2 is a free hobby project, and every idea, bug report and fix is welcome.

## Ground rules

1. **No BIOS files, games or copyrighted assets** in issues, pull requests or releases. Not even links to them.
2. **No Sony logos, sounds, fonts or names** in the app's look. NOVX2 has its own original design.
3. **Be kind.** Treat everyone with respect.

## How to help

- **Found a bug?** Open an issue: say what you did, what you expected, and what happened. Add your OS (Mac/Windows) and a screenshot if you can.
- **Have an idea?** Open an issue with the "idea" label.
- **Want to change code?**
  1. Fork the repo and make a branch.
  2. Keep changes small and focused.
  3. Test the home screen with keyboard **and** a controller if you have one.
  4. Open a pull request explaining what changed and why.

## Code style

- Plain HTML, CSS and JavaScript (ES modules) for now — no build step.
- Small files with one job each.
- Animate with `transform` and `opacity` where possible so it stays smooth.
- Respect `prefers-reduced-motion`.
