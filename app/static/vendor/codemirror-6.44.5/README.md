# CodeMirror

[CodeMirror 6](https://codemirror.net) and its Markdown parser, MIT licensed, in one file for the Markdown editor in `app/static/js/md_live/`. The folder has the version of `@codemirror/view`.

To build it again, in an empty folder with `entry.js` and `no-html.js` from here:

```sh
npm init -y
npm install --ignore-scripts esbuild@0.28.2 @codemirror/state@6.7.6 @codemirror/view@6.44.5 @codemirror/commands@6.11.2 @codemirror/language@6.13.1 @codemirror/lang-markdown@6.5.3 @codemirror/search@6.7.3 @lezer/markdown@1.8.3
npx esbuild entry.js --bundle --minify --format=iife --global-name=CodeMirror --target=es2020 --alias:@codemirror/lang-html=./no-html.js --outfile=codemirror.js
```
