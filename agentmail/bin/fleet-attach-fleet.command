#!/bin/zsh
exec "${TMUX_BIN:-tmux}" attach -t "${IAC_GRID_SESSION:-fleet}:${IAC_GRID_WINDOW:-seats}"
