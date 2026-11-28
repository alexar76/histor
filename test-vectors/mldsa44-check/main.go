// Checks the ML-DSA-44 cosignature vectors of ../vectors.json (checkpoints.mldsa44) with Go's
// standard library (crypto/mldsa, Go 1.27 or newer). The vectors are made by dilithium-py, a
// pure-Python implementation; this program shares no code with it.
//
//	cd test-vectors/mldsa44-check && go run . ../vectors.json
//
// It derives the key pair from the published seed, rebuilds the verifier key and the
// CosignedSubtree bytes from the checkpoint text, verifies the cosignature, signs again with the
// deterministic variant and compares the bytes, and checks that every negative line is refused.
package main

import (
	"bytes"
	"crypto/mldsa"
	"crypto/sha256"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"strconv"
	"strings"
)

type negative struct {
	Name string `json:"name"`
	Text string `json:"text"`
	Vkey string `json:"vkey"`
	Line string `json:"line"`
}

type vectors struct {
	Checkpoints struct {
		CheckpointText string `json:"checkpointText"`
		Mldsa44        struct {
			Name               string `json:"name"`
			SeedHex            string `json:"seedHex"`
			Vkey               string `json:"vkey"`
			Timestamp          uint64 `json:"timestamp"`
			CosignedSubtreeHex string `json:"cosignedSubtreeHex"`
			CosignatureLine    string `json:"cosignatureLine"`
			ExtensionLine      struct {
				Text string `json:"text"`
			} `json:"extensionLine"`
			Negative []negative `json:"negative"`
		} `json:"mldsa44"`
	} `json:"checkpoints"`
}

func fail(format string, a ...any) {
	fmt.Printf("FAIL: "+format+"\n", a...)
	os.Exit(1)
}

// parseVkey splits at the first two '+' only: the base64 part may hold more.
func parseVkey(v string) (name string, pub []byte) {
	parts := strings.SplitN(v, "+", 3)
	if len(parts) != 3 {
		fail("vkey is not three parts")
	}
	raw, err := base64.StdEncoding.DecodeString(parts[2])
	if err != nil || len(raw) != 1+1312 || raw[0] != 0x06 {
		fail("vkey %s: not a type-0x06 key of 1312 bytes", parts[0])
	}
	sum := sha256.Sum256(append(append([]byte(parts[0]), '\n'), raw...))
	if hex.EncodeToString(sum[:4]) != parts[1] {
		fail("vkey %s: key id does not recompute", parts[0])
	}
	return parts[0], raw[1:]
}

// subtree builds CosignedSubtree for a checkpoint cosignature from the first three lines of text.
func subtree(cosigner string, timestamp uint64, text string) []byte {
	lines := strings.Split(text, "\n")
	if len(lines) < 4 {
		fail("checkpoint text has fewer than three lines")
	}
	size, err := strconv.ParseUint(lines[1], 10, 64)
	if err != nil {
		fail("tree size: %v", err)
	}
	root, err := base64.StdEncoding.DecodeString(lines[2])
	if err != nil || len(root) != 32 {
		fail("root hash is not 32 bytes")
	}
	var b bytes.Buffer
	b.WriteString("subtree/v1\n\x00")
	b.WriteByte(byte(len(cosigner)))
	b.WriteString(cosigner)
	binary.Write(&b, binary.BigEndian, timestamp)
	b.WriteByte(byte(len(lines[0])))
	b.WriteString(lines[0])
	binary.Write(&b, binary.BigEndian, uint64(0))
	binary.Write(&b, binary.BigEndian, size)
	b.Write(root)
	return b.Bytes()
}

// verifyLine reports whether line is a valid ML-DSA-44 checkpoint cosignature over text under vkey.
func verifyLine(line, text, vkey string) bool {
	name, pub := parseVkey(vkey)
	rest, ok := strings.CutPrefix(strings.TrimSuffix(line, "\n"), "— ")
	if !ok {
		return false
	}
	lineName, b64, ok := strings.Cut(rest, " ")
	if !ok || lineName != name {
		return false
	}
	raw, err := base64.StdEncoding.DecodeString(b64)
	if err != nil || len(raw) != 4+8+2420 {
		return false
	}
	sum := sha256.Sum256(append(append(append([]byte(name), '\n'), 0x06), pub...))
	if !bytes.Equal(raw[:4], sum[:4]) {
		return false
	}
	pk, err := mldsa.NewPublicKey(mldsa.MLDSA44(), pub)
	if err != nil {
		return false
	}
	return mldsa.Verify(pk, subtree(name, binary.BigEndian.Uint64(raw[4:12]), text), raw[12:], nil) == nil
}

func main() {
	path := "../vectors.json"
	if len(os.Args) > 1 {
		path = os.Args[1]
	}
	data, err := os.ReadFile(path)
	if err != nil {
		fail("%v", err)
	}
	var v vectors
	if err := json.Unmarshal(data, &v); err != nil {
		fail("%v", err)
	}
	c := v.Checkpoints.Mldsa44
	text := v.Checkpoints.CheckpointText

	seed, _ := hex.DecodeString(c.SeedHex)
	sk, err := mldsa.NewPrivateKey(mldsa.MLDSA44(), seed)
	if err != nil {
		fail("key from seed: %v", err)
	}
	name, pub := parseVkey(c.Vkey)
	if name != c.Name || !bytes.Equal(sk.PublicKey().Bytes(), pub) {
		fail("the seed does not give the key in the vkey")
	}
	fmt.Printf("seed gives the public key in the vkey (1312 bytes, %d '+' in the base64 part)\n",
		strings.Count(c.Vkey, "+")-2)

	msg := subtree(c.Name, c.Timestamp, text)
	if hex.EncodeToString(msg) != c.CosignedSubtreeHex {
		fail("CosignedSubtree bytes differ")
	}
	fmt.Printf("CosignedSubtree rebuilt from the checkpoint text: same %d bytes\n", len(msg))

	if !verifyLine(c.CosignatureLine, text, c.Vkey) {
		fail("the cosignature does not verify")
	}
	fmt.Println("cosignature verifies")

	sig, err := sk.SignDeterministic(msg, &mldsa.Options{})
	if err != nil {
		fail("sign: %v", err)
	}
	raw, _ := base64.StdEncoding.DecodeString(strings.SplitN(strings.TrimSuffix(c.CosignatureLine, "\n"), " ", 3)[2])
	if !bytes.Equal(raw[12:], sig) {
		fail("deterministic signature differs")
	}
	fmt.Printf("deterministic signature made here: same %d bytes\n", len(sig))

	if !verifyLine(c.CosignatureLine, c.ExtensionLine.Text, c.Vkey) {
		fail("the cosignature should verify over the text with an extension line")
	}
	fmt.Println("same line verifies over the text with an extension line (not covered)")

	for _, n := range c.Negative {
		if verifyLine(n.Line, n.Text, n.Vkey) {
			fail("negative %s verifies", n.Name)
		}
		fmt.Printf("refused: %s\n", n.Name)
	}
	fmt.Println("all checks agree with the file")
}
