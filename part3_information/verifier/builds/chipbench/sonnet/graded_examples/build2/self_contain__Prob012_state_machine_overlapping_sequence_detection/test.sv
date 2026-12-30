`timescale 1ns/1ps
// Testbench: input data changes after clock edges only (random "noise" at +1ns, final value at +7ns).
// flag is compared at +2.5, +4.5, +6.5, +8.5, +9.5 after every posedge.
// The prompt only says "reset is active low" (sync/async not stated; the graded examples all use async), so reset is only
// changed right after a clock edge (+1ns) and is always held across >= 1 clock edge (no glitches). If flag==1 when reset is
// asserted, comparisons are skipped until the next clock edge (a sync-reset design clears flag then, an async one earlier).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst = 0;
    reg data = 0;
    wire f_ref, f_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(f_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(f_dut));

    integer errors = 0, samples = 0;
    reg skip = 0;
    task automatic check(input integer tag);
        begin
            if (!skip) begin
                samples = samples + 1;
                if (f_ref !== f_dut) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d flag ref=%b dut=%b", $time, tag, f_ref, f_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        skip = 0;
        #2.5 check(1);
        #2   check(2);
        #2   check(3);
        #2   check(4);
        #1   check(5);
    end

    // ------------------------------------------------------------------ stimulus primitives
    task automatic rst_low;
        begin
            rst = 0;
            if (f_ref === 1'b1) skip = 1;     // lenient window
        end
    endtask

    // one clock cycle: wait posedge; +1 noise on data (+ reset action); +7 final data value (sampled at next posedge)
    // ract: 0 none, 1 assert@+1, 2 release@+1
    task automatic step(input d, input integer ract);
        begin
            @(posedge clk); #1;
            data = $urandom;
            if (ract == 1) rst_low;
            if (ract == 2) rst = 1;
            #6;
            data = d;
            #1;
        end
    endtask

    integer pend_rel = 0;                    // release to be performed together with the next data bit
    task automatic send(input d);
        begin
            step(d, pend_rel);
            pend_rel = 0;
        end
    endtask

    // reset event: assert at +1 of the cycle carrying d, hold for 1 + extra clock edges, release with the next bit
    task automatic rev(input integer extra, input d);
        integer q;
        begin
            step(d, 1);
            for (q = 0; q < extra; q = q + 1) step($urandom, 0);
            pend_rel = 2;
        end
    endtask

    task automatic rnd(input integer n);
        integer q;
        begin for (q = 0; q < n; q = q + 1) send($urandom); end
    endtask
    task automatic bits(input [63:0] v, input integer n);   // MSB first
        integer q;
        begin for (q = n - 1; q >= 0; q = q - 1) send(v[q]); end
    endtask
    task automatic run(input v, input integer n);
        integer q;
        begin for (q = 0; q < n; q = q + 1) send(v); end
    endtask

    localparam [3:0] PAT = 4'b1011;

    integer i, j, k, s, r, rep, len;
    reg [3:0] w;
    initial begin
        // ---- initial reset, release together with the first bit; pattern right after reset
        step(0, 0); step(1, 0); step(0, 0);
        pend_rel = 2;
        bits(PAT, 4); run(0, 5);
        // ---- overlapping and adjacent occurrences
        bits(8'b10110111, 8); run(0, 4);                 // twice (the example of the spec)
        bits(7'b1011011, 7); run(0, 4);
        bits(10'b1011011011, 10); run(0, 4);
        bits(8'b1011_1011, 8); run(0, 4);
        bits(8'b1011_0101, 8); bits(9'b10101_1011, 9); run(0, 4);
        bits(6'b101011, 6); bits(7'b1010_1011, 7); bits(7'b1011_011, 7); run(1, 4); run(0, 4);
        bits(PAT, 4); bits(PAT, 4); bits(PAT, 4); run(1, 3);
        // ---- all 10-bit words from the reset state (every FSM path), followed by idle zeros
        for (i = 0; i < 1024; i = i + 1) begin
            rev(0, 0);
            bits(i, 10);
            run(0, 3);
        end
        // ---- all 8-bit words back to back without reset (state carries over)
        for (i = 0; i < 256; i = i + 1) bits(i, 8);
        for (i = 255; i >= 0; i = i - 1) begin bits(i, 8); send(i[0]); end
        // ---- pattern at all alignments, near misses
        for (i = 0; i < 200; i = i + 1) begin
            rnd($urandom_range(0, 8)); bits(PAT, 4); rnd($urandom_range(0, 3));
        end
        for (s = 0; s < 4; s = s + 1)
            for (rep = 0; rep < 6; rep = rep + 1) begin
                rnd($urandom_range(0, 6)); bits(PAT ^ (4'd1 << s), 4); if (rep[0]) bits(PAT, 4); rnd($urandom_range(0, 3));
            end
        run(0, 40); run(1, 40); run(0, 20); bits(PAT, 4); run(1, 20);
        for (i = 0; i < 40; i = i + 1) bits(2'b10, 2);
        for (i = 0; i < 40; i = i + 1) bits(3'b101, 3);
        for (i = 0; i < 40; i = i + 1) bits(3'b011, 3);
        // ---- reset in the middle of the pattern (k bits before the reset), several hold lengths, then the rest of the pattern
        for (s = 0; s < 3; s = s + 1) begin
            for (rep = 0; rep < 3; rep = rep + 1)
                for (k = 0; k < 8; k = k + 1) begin
                    rnd($urandom_range(0, 3));
                    if (k <= 4) bits(PAT >> (4 - k), k);
                    else begin bits(PAT, 4); rnd(k - 4); end
                    rev(s * 2, (k < 4) ? PAT[3 - k] : $urandom);
                    if (k < 4) bits(PAT, 3 - k);
                    rnd(3); bits(PAT, 4); rnd(4);
                end
            // reset while the accept state / flag is shown
            for (k = 0; k < 4; k = k + 1) begin
                bits(PAT, 4); rev(s, k[0]); bits(PAT, 4); rnd(3);
                bits(PAT, 4); rnd(1); rev(s, k[1]); bits(PAT, 4); rnd(3);
            end
        end
        // ---- random streams (biased), pattern fragments, random resets
        for (rep = 0; rep < 3; rep = rep + 1) begin
            for (i = 0; i < 4000; i = i + 1) begin
                r = $urandom_range(0, 99);
                if (r < 25) bits(PAT, 4);
                else if (r < 45) begin w = PAT ^ (4'd1 << $urandom_range(0, 3)); bits(w, 4); end
                else if (r < 60) begin len = $urandom_range(1, 3); bits(PAT >> (4 - len), len); end
                else if (r < 70) run($urandom, $urandom_range(1, 8));
                else rnd($urandom_range(1, 8));
                if ($urandom_range(0, 40) == 0) rev($urandom_range(0, 3), $urandom);
            end
        end
        // ---- pure random with frequent resets, then pure random without
        for (i = 0; i < 6000; i = i + 1) begin
            send($urandom);
            if ($urandom_range(0, 24) == 0) rev($urandom_range(0, 2), $urandom);
        end
        for (i = 0; i < 6000; i = i + 1) send($urandom);
        // ---- finish
        bits(PAT, 4); rnd(3);
        step(0, 1); step(0, 0); step(1, 2); step(0, 0); step(1, 0);
        @(posedge clk); #9.7;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
