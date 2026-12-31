# Veil Mono

Veil Mono is a free monospace font that shows private details and hidden characters as you
type. The rules are inside the font file, so there is no plugin and no program to run.
[Try it in your browser](https://complydoc.io/veil-mono/).

There are two fonts:

- **Veil Mono Highlight** colours what it finds. You can still read it.
- **Veil Mono Redact** draws solid blocks over private details and keys. Use it for a call, a
  recording or a screenshot.

!!! warning "The text does not change"

    The font changes what you see. A copy, a paste, a saved file or a message to an AI
    provider still carries every character. To mask the text itself, use
    [`cd.load`](load.md), the [gateway](gateway.md) or
    [Veil for Mac](https://complydoc.io/veil/).

## Install it

On a Mac with Homebrew:

```sh
brew install --cask complydoc/tap/font-veil-mono
```

Or install the files yourself:

1. Download [VeilMono-0.1.0.zip](https://complydoc.io/veil-mono/VeilMono-0.1.0.zip) and open it.
2. Open each `.ttf` file and choose **Install**.
3. Restart your editor, then choose one of the two fonts.

### VS Code and Cursor

Add this to `settings.json`:

```json
"editor.fontFamily": "Veil Mono Highlight",
"editor.fontLigatures": true,
"editor.wordWrap": "off"
```

The rules use the same font feature as ligatures, so they need `fontLigatures`.

### A web page

The zip also holds the `.woff2` files. Host them with your site:

```css
@font-face {
  font-family: "Veil Mono Redact";
  src: url("/fonts/VeilMono-Redact.woff2") format("woff2");
}

.private {
  font-family: "Veil Mono Redact", monospace;
  letter-spacing: normal;
  white-space: pre;
}
```

Keep `letter-spacing` at `normal`. Browsers turn some font features off when letters are
spaced. The text is still in the page source, so do not use the font to keep a value from a
visitor.

## What it finds

[How the font works](https://github.com/complydoc/veil-mono/blob/main/docs/how-it-works.md)
explains the rules, with a diagram.

| Kind | Examples | Highlight | Redact |
| --- | --- | --- | --- |
| Bank details | IBANs of 32 countries, 16-digit cards, American Express | Yellow | Covered |
| Emails | `ana@example.pt` | Yellow | Covered |
| Keys | OpenAI, Anthropic, GitHub, GitLab, AWS, Google, Slack, Stripe, npm, Hugging Face, JWT | Red | Covered |
| Instructions to a model | `ignore previous instructions`, `system prompt`, `<\|im_start\|>` | Purple | Purple |
| Hidden characters | Zero-width, text direction and Unicode tag characters | Purple | Purple |

## Limits

- **Line wrapping.** When a value wraps onto a second line, the rest of it can show. Turn
  wrapping off before you share your screen.
- **While you type.** A key shows until enough of it is there to recognise. An IBAN shows until
  about 12 to 15 characters are typed.
- **Native Mac apps.** TextEdit and other apps that draw text with macOS drop hidden characters,
  so the font cannot show them. The other rules work there. Chrome shows all of them.
- **Names, addresses and phone numbers** are not found.
- **No check digits.** A font cannot do arithmetic, so a run of digits shaped like a card is
  marked too, such as `2024 3000 4000 5000`.
- **Length.** A block is as long as the value under it.
- **One weight.** There is only Regular, without the ligatures and alternate letters of Geist
  Mono.

It is tested in Chrome and in a native Mac text view. Try it in your own app before you rely
on it.

## Licence

SIL Open Font License 1.1. Veil Mono is made from
[Geist Mono](https://github.com/vercel/geist-font), which has the same licence.
