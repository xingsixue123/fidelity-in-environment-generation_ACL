`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (data at +6, reset at a chosen offset); outputs are sampled at +1.5, +5.5, +8.5,
// +12.5, +15.5 and +19.5 after each posedge (never coincident with a stimulus change).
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
    integer seed    = 32'h1badf00d;
    integer rprob   = 0;      // per-mille probability of a reset event per cycle (random phases)
    reg     known   = 1'b0;   // set once the first reset edge has happened

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    task chk;
        begin
            if (known) begin
                samples = samples + 1;
                if (match_ref !== match_dut) begin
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
        if (rst_n === 1'b0) known = 1'b1;
        #1.5 chk;
        #4   chk;
        #3   chk;
        #4   chk;
        #3   chk;
        #4   chk;
    end

    // One clock cycle, started right after a posedge.
    //  rm: 0 = rst_n unchanged, 1 = assert rst_n(low) at +roff, 2 = release at +roff,
    //      3 = low pulse at +roff .. +roff+2 (no clock edge inside the pulse)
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

    // random-reset cycle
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

    // assert reset at +3 of this cycle, keep it across n clock edges, release at +4; the data
    // of the releasing cycle (fb) is the first bit seen with rst_n=1
    task do_reset(input integer n, input fb);
        integer i;
        begin
            cyc(rnd(2), 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(rnd(2), 0, 0);
            cyc(fb, 2, 4);
        end
    endtask

    // send n bits of v, MSB first (no reset events)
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

    localparam [7:0] PAT = 8'b0111_0001;

    integer k, it, r, nb, fl, v;
    reg [7:0] w;

    initial begin
        rst_n = 1'b0; a = 1'b0;
        @(posedge clk);
        cyc(1'b0, 0, 0);
        cyc(1'b1, 0, 0);
        cyc(1'b0, 0, 0);
        cyc(1'b1, 2, 3);                      // release; first bit seen with rst_n=1 is 1

        // 1) reset supplies the leading zero:  [0000 0000] 1 1 1 0 0 0 1 -> a_tem == pattern
        sbits(7'b110_0001, 7);
        ones(10);
        // 2) plain pattern between ones
        sbits(PAT, 8);
        ones(10);
        // 3) overlapped (shared "01") and back-to-back occurrences
        sbits(14'b0111_0001_1100_01, 14);
        ones(10);
        sbits(PAT, 8); sbits(PAT, 8); sbits(PAT, 8);
        ones(10);
        // 4) single-bit-flipped patterns (near misses), each between ones, plus 9/10-bit variants
        for (k = 0; k < 8; k = k + 1) begin
            w = PAT ^ (8'd1 << k);
            ones(9);
            sbits(w, 8);
            ones(9);
            zeros(9);
        end
        ones(9); sbits({1'b0, PAT}, 9); ones(9);
        ones(9); sbits({PAT, 1'b0}, 9); ones(9);
        ones(9); sbits({1'b1, PAT}, 9); ones(9);
        ones(9); sbits({PAT, 1'b1}, 9); ones(9);
        zeros(12); sbits(PAT, 8); zeros(12);
        // 5) every 8-bit window value through an LFSR (period 255) twice
        v = 8'h5a;
        for (k = 0; k < 520; k = k + 1) begin
            r = v[7] ^ v[5] ^ v[4] ^ v[3];
            v = {v[6:0], r[0]};
            cyc(r[0], 0, 0);
        end
        // 6) reset in the middle of the pattern, held over edges / pulse between edges
        ones(3); sbits(4'b0111, 4); do_reset(2, 1'b0); sbits(3'b001, 3); ones(9);   // 0111 | rst | 0 001 -> no match
        ones(3); sbits(7'b0111000, 7); cyc(1'b0, 3, 3); cyc(1'b1, 0, 0); ones(9);    // pulse, then 1: a_tem=0000_0001
        ones(3); sbits(7'b0111000, 7); cyc(1'b1, 3, 9); ones(10);                    // pulse in the cycle of the last bit
        // reset in the cycle right after the last pattern bit (match about to rise at next edge)
        ones(3); sbits(PAT, 8); do_reset(1, 1'b1); ones(10);
        ones(3); sbits(PAT, 8); cyc(1'b1, 3, 4); ones(10);
        // reset while match is high (falls immediately), several offsets
        for (k = 1; k <= 17; k = k + 4) begin
            ones(3); sbits(PAT, 8); cyc(1'b1, 0, 0); cyc(1'b1, 3, k); ones(10);
            ones(3); sbits(PAT, 8); cyc(1'b1, 0, 0); cyc(1'b1, 1, k); cyc(1'b1, 2, 8); ones(10);
        end
        // reset active at the edge of the final pattern bit: that bit is not shifted in
        ones(3); sbits(7'b0111000, 7); cyc(1'b1, 1, 3); cyc(1'b1, 2, 5); ones(10);
        // after reset, the (zero) reset value forms the leading 0 again
        do_reset(3, 1'b1); sbits(6'b110001, 6); ones(10);
        do_reset(1, 1'b1); sbits(6'b110001, 6); ones(10);
        do_reset(2, 1'b0); sbits(7'b1110001, 7); ones(10);

        // 7) random phases: pattern injection, near misses, random bits; reset events
        for (it = 0; it < 6; it = it + 1) begin
            if (it == 0) rprob = 0; else if (it == 1) rprob = 5; else if (it == 2) rprob = 20;
            else if (it == 3) rprob = 60; else if (it == 4) rprob = 8; else rprob = 120;
            for (k = 0; k < 900; k = k + 1) begin
                r = rnd(12);
                if (r < 3) begin
                    for (nb = 7; nb >= 0; nb = nb - 1) rcyc(PAT[nb]);
                end else if (r < 5) begin
                    w = PAT ^ (8'd1 << rnd(8));
                    for (nb = 7; nb >= 0; nb = nb - 1) rcyc(w[nb]);
                end else if (r < 6) begin
                    // overlapped occurrence
                    for (nb = 7; nb >= 0; nb = nb - 1) rcyc(PAT[nb]);
                    for (nb = 5; nb >= 0; nb = nb - 1) rcyc(PAT[nb]);
                end else begin
                    fl = 1 + rnd(10);
                    for (nb = 0; nb < fl; nb = nb + 1) rcyc(rnd(2));
                end
            end
            rprob = 0;
            if (rst_n === 1'b0) cyc(1'b0, 2, 5);
            ones(10);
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
