`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (wave_choice at +6, reset at a chosen offset); outputs are sampled at +1.5, +5.5,
// +8.5, +12.5, +15.5 and +19.5 after each posedge.
//
// Open points of the spec and how they are handled:
//  * the first change of a freshly selected square wave happens after 10 clocks counted
//    from the first edge that sees the selection (RefModule, variant A) or after 11
//    (Ref_siggen #(11), variant B).  The DUT must follow one of the two consistently over the
//    whole run (errors = min(errors_A, errors_B)); steady state (10 clocks each level) is exact.
//  * selecting the square wave while wave == 20 is ambiguous ("keeps 20 for 10 clocks, then is
//    20 for 10 clocks" vs. toggling to 0); the stimulus never makes that selection.
//  * wave_choice = 3 is never applied.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg       rst_n;
    reg [1:0] wave_choice;
    wire [4:0] wA, wB, wD;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wA));
    Ref_siggen #(.HOLD(11)) good2 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wB));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wD));

    integer errA = 0, errB = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h51697205;
    integer rprob   = 0;
    reg     known   = 1'b0;
    reg [1:0] ch_now = 2'd0;

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    task chk;
        begin
            if (known) begin
                samples = samples + 1;
                if (wD !== wA) begin
                    errA = errA + 1;
                    if (nprint < 10) begin
                        nprint = nprint + 1;
                        $display("MISMATCH(A) t=%0t rst_n=%b ch=%0d refA=%0d refB=%0d dut=%0d", $time, rst_n, wave_choice, wA, wB, wD);
                    end
                end
                if (wD !== wB) errB = errB + 1;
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

    reg [1:0] eff;
    task cyc(input [1:0] ch, input [1:0] rm, input integer roff);
        integer t;
        begin
            for (t = 1; t <= 19; t = t + 1) begin
                #1;
                if (t == 6) begin
                    eff = ch;
                    // never select the square wave while wave is 20 (open point of the spec)
                    if (ch == 2'd0 && ch_now != 2'd0 && (wA == 5'd20 || wB == 5'd20 || wD === 5'd20)) eff = ch_now;
                    if (eff == 2'd3) eff = ch_now;
                    wave_choice = eff;
                    ch_now = eff;
                end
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

    task rcyc(input [1:0] ch);
        integer ro;
        begin
            ro = 1 + rnd(16);
            if (rst_n === 1'b0) begin
                if (rnd(2) == 0) cyc(ch, 2, ro); else cyc(ch, 0, 0);
            end else if (rnd(1000) < rprob) begin
                if (rnd(2) == 0) cyc(ch, 1, ro); else cyc(ch, 3, ro);
            end else cyc(ch, 0, 0);
        end
    endtask

    // reset across n clock edges; the releasing cycle already carries choice fb
    task do_reset(input integer n, input [1:0] fb);
        integer i;
        begin
            cyc(ch_now, 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(ch_now, 0, 0);
            cyc(fb, 2, 4);
        end
    endtask

    task run(input [1:0] ch, input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(ch, 0, 0);
        end
    endtask

    task rrun(input [1:0] ch, input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) rcyc(ch);
        end
    endtask

    // reset (held 1 or 2 edges, or a pulse between edges) and start with choice ch for n cycles
    task rst_run(input [1:0] ch, input integer n);
        begin
            case (rnd(3))
                0: do_reset(1, ch);
                1: do_reset(2, ch);
                default: begin cyc(ch_now, 3, 2 + rnd(10)); cyc(ch, 0, 0); end
            endcase
            run(ch, n - 1);
        end
    endtask

    integer L, k, it, r, c, len, sw;

    initial begin
        rst_n = 1'b0; wave_choice = 2'd0;
        @(posedge clk);
        cyc(2'd0, 0, 0);
        cyc(2'd0, 0, 0);
        cyc(2'd0, 0, 0);
        cyc(2'd0, 2, 3);                          // release with the square wave selected
        run(2'd0, 75);                            // initial hold + 3 full periods
        // reset in the middle of the square wave, then square again
        rst_run(2'd0, 40);
        run(2'd0, 13); do_reset(1, 2'd0); run(2'd0, 45);
        run(2'd0, 25); cyc(2'd0, 3, 5); run(2'd0, 45);
        // sawtooth and triangle straight after reset (including a mid-cycle async reset pulse)
        rst_run(2'd1, 60);
        rst_run(2'd2, 100);
        do_reset(3, 2'd1); run(2'd1, 50);
        do_reset(1, 2'd2); run(2'd2, 100);
        // reset hits in the middle of sawtooth / triangle (async: wave clears at once)
        for (k = 1; k <= 17; k = k + 2) begin
            run(2'd1, 7); cyc(2'd1, 1, k); cyc(2'd1, 2, 6); run(2'd1, 12);
            run(2'd2, 9); cyc(2'd2, 3, k); run(2'd2, 12);
        end
        // sawtooth -> triangle at every value, triangle -> sawtooth at every position of the period
        for (L = 1; L <= 25; L = L + 1) begin
            rst_run(2'd1, L); run(2'd2, 48);
        end
        for (L = 1; L <= 45; L = L + 1) begin
            rst_run(2'd2, L); run(2'd1, 30);
        end
        // sawtooth / triangle -> square at every value (selection at wave==20 is skipped by cyc)
        for (L = 1; L <= 25; L = L + 1) begin
            rst_run(2'd1, L); run(2'd0, 48);
        end
        for (L = 1; L <= 45; L = L + 1) begin
            rst_run(2'd2, L); run(2'd0, 48);
        end
        // square -> sawtooth / triangle at every position of the period; back and forth
        for (L = 1; L <= 45; L = L + 1) begin
            rst_run(2'd0, L); run(2'd1, 30);
            rst_run(2'd0, L); run(2'd2, 50);
        end
        // quick switching
        for (k = 0; k < 6; k = k + 1) begin
            rst_run(2'd1, 5 + k); run(2'd2, 3); run(2'd1, 2); run(2'd0, 1 + k); run(2'd2, 1); run(2'd1, 1); run(2'd0, 30);
            rst_run(2'd2, 12 + k); run(2'd0, 2); run(2'd2, 4); run(2'd1, 1); run(2'd2, 1); run(2'd0, 12 + 3 * k); run(2'd1, 30);
        end
        // square wave restarted by a selection at various points: a half period of 10 must restart
        for (L = 1; L <= 24; L = L + 1) begin
            rst_run(2'd0, 12 + L); run(2'd1, 2 + (L % 3)); run(2'd0, 45);
            run(2'd2, 1); run(2'd0, L); run(2'd1, 1); run(2'd0, 45);
        end

        // random phases: choice runs of random length, random resets
        for (it = 0; it < 6; it = it + 1) begin
            if (it == 0) rprob = 0; else if (it == 1) rprob = 4; else if (it == 2) rprob = 15;
            else if (it == 3) rprob = 40; else if (it == 4) rprob = 8; else rprob = 90;
            for (k = 0; k < 450; k = k + 1) begin
                c = rnd(3);
                r = rnd(10);
                if (r < 4) len = 1 + rnd(3);
                else if (r < 7) len = 4 + rnd(12);
                else len = 16 + rnd(45);
                rrun(c, len);
            end
            rprob = 0;
            if (rst_n === 1'b0) cyc(ch_now, 2, 5);
            run(2'd1, 3);
        end
        run(2'd2, 5);
        @(posedge clk);
        #25;
        $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", (errA < errB) ? errA : errB, samples);
endmodule
