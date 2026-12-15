// Command dank16 prints the DMS dank16 terminal palette as matugen import JSON,
// for machines without DMS. It must be built inside a dux-shell checkout
// (core/cmd/dank16) because the palette code is an internal package there.
package main

import (
	"flag"
	"fmt"
	"os"

	"github.com/duxlabs-dev/dux-shell/core/internal/dank16"
)

func main() {
	opts := dank16.VariantOptions{UseDPS: true}
	flag.StringVar(&opts.PrimaryDark, "primary-dark", "", "primary color of the dark scheme")
	flag.StringVar(&opts.PrimaryLight, "primary-light", "", "primary color of the light scheme")
	flag.StringVar(&opts.BackgroundDark, "surface-dark", "", "surface color of the dark scheme")
	flag.StringVar(&opts.BackgroundLight, "surface-light", "", "surface color of the light scheme")
	flag.StringVar(&opts.ContainerDark, "container-dark", "", "primary container color of the dark scheme")
	flag.StringVar(&opts.ContainerLight, "container-light", "", "primary container color of the light scheme")
	flag.StringVar(&opts.Profile, "profile", "default", "terminal palette: default, low, medium or high")
	flag.BoolVar(&opts.IsLightMode, "light", false, "make the light variant the default")
	flag.Parse()

	if opts.PrimaryDark == "" {
		fmt.Fprintln(os.Stderr, "dank16: --primary-dark is required")
		os.Exit(2)
	}
	if opts.PrimaryLight == "" {
		opts.PrimaryLight = opts.PrimaryDark
	}
	fmt.Print(dank16.GenerateVariantJSON(dank16.GenerateVariantPalette(opts)))
}
