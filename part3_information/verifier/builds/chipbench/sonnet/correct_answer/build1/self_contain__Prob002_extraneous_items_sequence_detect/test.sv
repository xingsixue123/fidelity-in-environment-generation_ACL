`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (data at +6, reset at a chosen offset); outputs are sampled at +1.5, +5.5, +8.5,
// +12.5, +15.5 and +19.5 after each posedge (never coincident with a stimulus change).
//
// The spec does not define what the 9-bit window holds after reset ("initial state").  The
// reference clears it to zero; to stay neutral, in cycles whose expected value depends on
// window bits that were not yet shifted in since the reset (and that are not already
// contradicted by real bits) the DUT may answer either the reference value or 0.  A DUT
// that keeps stale pre-reset bits is still caught.  match is compared exactly otherwise,
// in particular while rst_n is low and immediately after an asynchronous reset.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg rst_n, a;
    wire match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    integer errors  = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h2c0ffee2;
    integer rprob   = 0;
    reg     known   = 1'b0;

    // ---- model of how many real bits the window holds since the last reset -------------
    reg [8:0] tsr   = 9'b0;       // real bits, bit 0 newest (valid for positions < nreal)
    integer   nreal = 0;
    reg       amb   = 1'b0;       // expected match depends on unspecified reset contents
    localparam [8:0] PATV = 9'b011_000_110;
    localparam [8:0] PATM = 9'b111_000_111;

    function amb_f(input [8:0] s, input integer n);
        integer p;
        reg fail, fill;
        begin
            fail = 1'b0; fill = 1'b0;
            for (p = 0; p < 9; p = p + 1) begin
                if (PATM[p]) begin
                    if (p < n) begin
                        if (s[p] !== PATV[p]) fail = 1'b1;
                    end else fill = 1'b1;
                end
            end
            amb_f = (!fail) && fill;
        end
    endfunction

    always @(negedge rst_n) begin   // asynchronous clear of the registers: match is 0 now
        nreal = 0;
        amb   = 1'b0;
    end

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    task chk;
        begin
            if (known) begin
                samples = samples + 1;
                // in an ambiguous cycle a window that does not hold 9 real bits since the reset may
                // legitimately yield "no match" (ones-filled / validity-tracked window); anything
                // else must equal the reference
                if (match_ref !== match_dut && !(amb && match_dut === 1'b0)) begin
                    errors = errors + 1;
                    if (nprint < 10) begin
                        nprint = nprint + 1;
                        $display("MISMATCH t=%0t rst_n=%b a=%b ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
                    end
                end
            end
        end
    endtask

    always @(posedge clk) begin
        if (rst_n === 1'b0) begin
            known = 1'b1;
            nreal = 0;
            amb   = 1'b0;
        end else begin
            // the output after this edge is derived from the window as it was before the edge
            amb   = amb_f(tsr, nreal);
            tsr   = {tsr[7:0], a};
            if (nreal < 9) nreal = nreal + 1;
        end
        #1.5 chk;
        #4   chk;
        #3   chk;
        #4   chk;
        #3   chk;
        #4   chk;
    end

    task cyc(input av, input [1:0] rm, input integer roff);
        integer t;
        begin
            for (t = 1; t <= 19; t = t + 1) begin
                #1;
                if (t == 6) a = av;
                if (rm == 1 && t == roff) rst_n = 1'b0;
                if (rm == 2 && t == roff) rst_n = 1'b1;
                if (rm == 3) begin
                    if (t == roff)     rst_n = 1'b0;
                    if (t == roff + 2) rst_n = 1'b1;
                end
            end
            @(posedge clk);
        end
    endtask

    task rcyc(input av);
        integer ro;
        begin
            ro = 1 + rnd(16);
            if (rst_n === 1'b0) begin
                if (rnd(2) == 0) cyc(av, 2, ro); else cyc(av, 0, 0);
            end else if (rnd(1000) < rprob) begin
                if (rnd(2) == 0) cyc(av, 1, ro); else cyc(av, 3, ro);
            end else cyc(av, 0, 0);
        end
    endtask

    task do_reset(input integer n, input fb);
        integer i;
        begin
            cyc(rnd(2), 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(rnd(2), 0, 0);
            cyc(fb, 2, 4);
        end
    endtask

    task sbits(input [31:0] v, input integer n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) cyc(v[i], 0, 0);
        end
    endtask

    task ones(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(1'b1, 0, 0);
        end
    endtask

    task zeros(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(1'b0, 0, 0);
        end
    endtask

    // random bit string of the 9-bit pattern 011xxx110 (mid random)
    task send_pat(input [8:0] w);
        integer nb;
        begin
            for (nb = 8; nb >= 0; nb = nb - 1) rcyc(w[nb]);
        end
    endtask

    integer k, it, r, nb, fl, v, m;
    reg [8:0] w;

    initial begin
        rst_n = 1'b0; a = 1'b0;
        @(posedge clk);
        cyc(1'b0, 0, 0);
        cyc(1'b1, 0, 0);
        cyc(1'b0, 0, 0);
        cyc(1'b1, 2, 3);
        ones(12);

        // 1) all eight middle values, preceded and followed by ones / zeros
        for (m = 0; m < 8; m = m + 1) begin
            sbits({3'b011, m[2:0], 3'b110}, 9);
            ones(12);
        end
        for (m = 0; m < 8; m = m + 1) begin
            zeros(10);
            sbits({3'b011, m[2:0], 3'b110}, 9);
            zeros(10);
            ones(10);
        end
        // 2) overlapping / back-to-back occurrences
        sbits(9'b011000110, 9); sbits(8'b11000110, 8); sbits(8'b11000110, 8); ones(12);   // chain sharing one bit
        sbits(9'b011111110, 9); sbits(9'b011010110, 9); sbits(9'b011101110, 9); ones(12);
        sbits(18'b011101110_011010110, 18); ones(12);
        sbits(12'b011011_011110, 12); ones(12);                                       // 011 011 011 110: only 011xxx110 windows count
        // 3) every single-bit flip of the 6 constrained positions (near misses), with many middles
        for (k = 0; k < 9; k = k + 1) begin
            for (m = 0; m < 8; m = m + 1) begin
                w = {3'b011, m[2:0], 3'b110} ^ (9'd1 << k);
                ones(10);
                sbits(w, 9);
                ones(10);
                zeros(10);
            end
        end
        // 4) front half right / back half wrong and vice versa, different spacings (8 and 10 bit)
        ones(10); sbits(10'b0110001110, 10); ones(10);
        ones(10); sbits(10'b0110000110, 10); ones(10);
        ones(10); sbits(8'b01100110, 8); ones(10);
        ones(10); sbits(8'b01110110, 8); ones(10);
        ones(10); sbits(10'b0111001101, 10); ones(10);
        ones(10); sbits(10'b0111110110, 10); ones(10);
        // 5) LFSR sweep through all 9-bit windows (period 511)
        v = 9'h0b5;
        for (k = 0; k < 1100; k = k + 1) begin
            r = v[8] ^ v[4];
            v = {v[7:0], r[0]};
            cyc(r[0], 0, 0);
        end
        // 6) resets inside a pattern (hold over edges / pulse between edges)
        ones(4); sbits(5'b01100, 5); do_reset(2, 1'b0); sbits(4'b0110, 4); ones(12);
        ones(4); sbits(7'b0110001, 7); cyc(1'b1, 3, 3); cyc(1'b1, 0, 0); cyc(1'b0, 0, 0); ones(12);
        ones(4); sbits(8'b01100011, 8); cyc(1'b0, 3, 9); ones(12);
        // reset right after the last pattern bit (match is 2 edges away) and between those edges
        ones(4); sbits(9'b011101110, 9); do_reset(1, 1'b1); ones(12);
        ones(4); sbits(9'b011101110, 9); cyc(1'b1, 3, 4); ones(12);
        ones(4); sbits(9'b011101110, 9); cyc(1'b1, 0, 0); do_reset(1, 1'b1); ones(12);
        ones(4); sbits(9'b011101110, 9); cyc(1'b1, 0, 0); cyc(1'b1, 3, 4); ones(12);
        // reset while match is high (async: falls at once), various offsets
        for (k = 1; k <= 17; k = k + 4) begin
            ones(4); sbits(9'b011101110, 9); cyc(1'b1, 0, 0); cyc(1'b1, 0, 0); cyc(1'b1, 3, k); ones(12);
            ones(4); sbits(9'b011101110, 9); cyc(1'b1, 0, 0); cyc(1'b1, 0, 0); cyc(1'b1, 1, k); cyc(1'b1, 2, 6); ones(12);
        end
        // reset active at the edge of the last bit
        ones(4); sbits(8'b01110111, 8); cyc(1'b0, 1, 3); cyc(1'b1, 2, 5); ones(12);
        // data presented during reset must not enter the window
        do_reset(4, 1'b1); ones(12);
        // pattern split across a reset at every position (1..8 bits before the reset), hold / pulse
        for (k = 1; k <= 8; k = k + 1) begin
            for (m = 0; m < 4; m = m + 1) begin
                w = 9'b011_101_110 ^ (m[0] ? 9'b000_010_000 : 9'b0);
                ones(4);
                for (nb = 8; nb > 8 - k; nb = nb - 1) cyc(w[nb], 0, 0);
                if (m[1]) begin
                    do_reset(1 + (m[0] ? 1 : 0), w[8 - k]);
                    for (nb = 8 - k - 1; nb >= 0; nb = nb - 1) cyc(w[nb], 0, 0);
                end else begin
                    // pulse between edges: the data bit of this cycle is the first one after the reset
                    cyc(w[8 - k], 3, 2 + 3 * m[0]);
                    for (nb = 8 - k - 1; nb >= 0; nb = nb - 1) cyc(w[nb], 0, 0);
                end
                ones(12);
            end
        end
        // after reset the last bits of a pattern whose head arrived before the reset must not match
        ones(4); sbits(6'b011111, 6); do_reset(2, 1'b1); sbits(3'b110, 3); ones(12);
        ones(4); sbits(5'b01111, 5); do_reset(1, 1'b1); sbits(4'b1110, 4); ones(12);

        // 7) random phases: pattern injection, near misses, random bits; reset events
        for (it = 0; it < 6; it = it + 1) begin
            if (it == 0) rprob = 0; else if (it == 1) rprob = 5; else if (it == 2) rprob = 20;
            else if (it == 3) rprob = 60; else if (it == 4) rprob = 8; else rprob = 120;
            for (k = 0; k < 800; k = k + 1) begin
                r = rnd(12);
                if (r < 3) begin
                    w = {3'b011, 3'(rnd(8)), 3'b110};
                    send_pat(w);
                end else if (r < 5) begin
                    w = {3'b011, 3'(rnd(8)), 3'b110} ^ (9'd1 << rnd(9));
                    send_pat(w);
                end else if (r < 6) begin
                    w = {3'b011, 3'(rnd(8)), 3'b110};
                    send_pat(w);
                    w = {3'b011, 3'(rnd(8)), 3'b110};
                    for (nb = 7; nb >= 0; nb = nb - 1) rcyc(w[nb]);   // shares one bit
                end else begin
                    fl = 1 + rnd(10);
                    for (nb = 0; nb < fl; nb = nb + 1) rcyc(rnd(2));
                end
            end
            rprob = 0;
            if (rst_n === 1'b0) cyc(1'b0, 2, 5);
            ones(12);
        end
        zeros(12);
        @(posedge clk);
        #25;
        $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
