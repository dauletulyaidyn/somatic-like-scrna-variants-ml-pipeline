// Count unique (cell barcode, UMI, gene) from STARsolo GX/CB/UB tags of a BAM; optional maxMB limits reading.
package main

import ("bufio";"bytes";"compress/flate";"encoding/binary";"fmt";"io";"os";"runtime";"sort";"strconv";"strings";"sync")

type job struct{ c []byte; out chan []byte }

func main() {
	bam, bcf, outp := os.Args[1], os.Args[2], os.Args[3]
	maxMB, _ := strconv.ParseInt(os.Args[4], 10, 64)
	ok := map[string]uint32{}
	b, e := os.ReadFile(bcf); if e != nil { panic(e) }
	for i, l := range strings.Fields(string(b)) { ok[strings.TrimSuffix(l, "-1")] = uint32(i) }
	f, e := os.Open(bam); if e != nil { panic(e) }
	r := bufio.NewReaderSize(f, 16<<20)
	jobs := make(chan job, 256); order := make(chan chan []byte, 256)
	for i := 0; i < runtime.GOMAXPROCS(0); i++ { go func() {
		for j := range jobs {
			d := flate.NewReader(bytes.NewReader(j.c)); o, e := io.ReadAll(d); if e != nil { panic(e) }
			j.out <- o } }() }
	go func() {
		var n int64; h := make([]byte, 18)
		for { if _, e := io.ReadFull(r, h); e != nil { if e != io.EOF { panic(e) }; break }
			bs := int(binary.LittleEndian.Uint16(h[16:])) + 1
			c := make([]byte, bs-18); if _, e := io.ReadFull(r, c); e != nil { panic(e) }
			ch := make(chan []byte, 1); order <- ch; jobs <- job{c[:len(c)-8], ch}
			n += int64(bs); if maxMB > 0 && n > maxMB<<20 { break } }
		close(order); close(jobs) }()
	pr, pw := io.Pipe()
	go func() { for ch := range order { pw.Write(<-ch) }; pw.Close() }()
	br := bufio.NewReaderSize(pr, 8<<20)
	u32 := func() int { var t [4]byte; if _, e := io.ReadFull(br, t[:]); e != nil { return -1 }; return int(int32(binary.LittleEndian.Uint32(t[:]))) }
	u32(); br.Discard(u32()); nr := u32(); refs := make([]string, nr); for i := 0; i < nr; i++ { l := u32(); q := make([]byte, l+4); io.ReadFull(br, q); refs[i] = string(q[:l-1]) }
	type ex struct{ s, e int32; g string }
	const BIN = 14
	bins := map[string]map[int32][]ex{}
	xb, e := os.ReadFile(os.Args[5]); if e != nil { panic(e) }
	for _, l := range strings.Split(string(xb), "\n") { p := strings.Split(strings.TrimSpace(l), "\t"); if len(p) < 5 { continue }
		a, _ := strconv.Atoi(p[3]); z, _ := strconv.Atoi(p[4]); k := p[0] + p[1]; if bins[k] == nil { bins[k] = map[int32][]ex{} }
		for q := int32(a >> BIN); q <= int32((z-1)>>BIN); q++ { bins[k][q] = append(bins[k][q], ex{int32(a), int32(z), p[2]}) } }
	// batches of records tagged in parallel
	type key struct{ g, c uint32; u uint32 }
	const SH = 64
	var sets [SH]map[key]struct{}; var mu [SH]sync.Mutex
	for i := range sets { sets[i] = map[key]struct{}{} }
	gid := map[string]uint32{}; var names []string; var gm sync.RWMutex
	var tot, prim, gx, used int64; var sm sync.Mutex
	recs := make(chan []byte, 64); var wg sync.WaitGroup
	for w := 0; w < 8; w++ { wg.Add(1); go func() { defer wg.Done()
		var t, p, g1, us int64
		for buf := range recs { for len(buf) > 0 {
			n := int(binary.LittleEndian.Uint32(buf)); a := buf[4 : 4+n]; buf = buf[4+n:]
			t++; fl := binary.LittleEndian.Uint16(a[14:]); if fl&0x904 != 0 { continue }; p++
			ls := int(binary.LittleEndian.Uint32(a[16:])); o := 32 + int(a[8]) + 4*int(binary.LittleEndian.Uint16(a[12:])) + (ls+1)/2 + ls
			var G, C, U string
			for x := a[o:]; len(x) > 3; { k := string(x[:2]); ty := x[2]; x = x[3:]
				switch ty { case 'Z': e := bytes.IndexByte(x, 0); if k == "GX" { G = string(x[:e]) } else if k == "CB" { C = string(x[:e]) } else if k == "UB" { U = string(x[:e]) }; x = x[e+1:]
				case 'A', 'c', 'C': x = x[1:]; case 's', 'S': x = x[2:]; case 'i', 'I', 'f': x = x[4:]
				default: panic("tag " + string(ty)) } }
			if a[9] != 255 { continue }
			sg := "+"; if fl&16 != 0 { sg = "-" }
			bm := bins[refs[int(binary.LittleEndian.Uint32(a[0:]))]+sg]; ps := int32(binary.LittleEndian.Uint32(a[4:]))
			var cand []string; first := true; cg := 32 + int(a[8])
			bs := ps; be := ps; nc := int(binary.LittleEndian.Uint16(a[12:]))
			chk := func() { if be == bs { return }; var h []string
				for _, x := range bm[bs>>BIN] { if x.s <= bs && x.e >= be { if first { h = append(h, x.g) } else { for _, y := range cand { if y == x.g { h = append(h, y); break } } } } }
				cand = h; first = false }
			for i := 0; i < nc; i++ { v := binary.LittleEndian.Uint32(a[cg+4*i:]); l := int32(v >> 4)
				switch v & 15 { case 0, 2, 7, 8: be += l; case 3: chk(); bs = be + l; be = bs } }
			chk(); if len(cand) != 1 { continue }; _ = G; G = cand[0]; g1++
			c, y := ok[C]; if !y || len(U) != 12 || U == "-" { continue }
			var v uint32; bad := false
			for i := 0; i < 12; i++ { q := strings.IndexByte("ACGT", U[i]); if q < 0 { bad = true; break }; v = v<<2 | uint32(q) }
			if bad { continue }; us++
			gm.RLock(); g, y := gid[G]; gm.RUnlock()
			if !y { gm.Lock(); g, y = gid[G]; if !y { g = uint32(len(names)); gid[G] = g; names = append(names, G) }; gm.Unlock() }
			s := (v ^ c) % SH; mu[s].Lock(); sets[s][key{g, c, v}] = struct{}{}; mu[s].Unlock() } }
		sm.Lock(); tot += t; prim += p; gx += g1; used += us; sm.Unlock() }() }
	batch := make([]byte, 0, 1<<20); var t [4]byte
	for { if _, e := io.ReadFull(br, t[:]); e != nil { break }
		n := int(binary.LittleEndian.Uint32(t[:])); s := len(batch); batch = append(batch, t[:]...); batch = append(batch, make([]byte, n)...)
		if _, e := io.ReadFull(br, batch[s+4:]); e != nil { batch = batch[:s]; break }
		if len(batch) > 900000 { recs <- batch; batch = make([]byte, 0, 1<<20) } }
	recs <- batch; close(recs); wg.Wait()
	cnt := make([]int, len(names)); um := 0
	for _, m := range sets { for k := range m { cnt[k.g]++; um++ } }
	ix := make([]int, len(names)); for i := range ix { ix[i] = i }; sort.Slice(ix, func(a, b int) bool { return names[ix[a]] < names[ix[b]] })
	o, _ := os.Create(outp); w := bufio.NewWriter(o); for _, i := range ix { fmt.Fprintf(w, "%s\t%d\n", names[i], cnt[i]) }; w.Flush(); o.Close()
	fmt.Println(bam[len(bam)-15:], "records", tot, "primary", prim, "uniqueGX", gx, "used", used, "UMI", um, "genes", len(names), names[:min(3, len(names))])
}
