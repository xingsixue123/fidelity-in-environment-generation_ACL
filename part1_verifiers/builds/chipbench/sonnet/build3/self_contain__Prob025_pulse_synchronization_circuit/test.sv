`timescale 1ns/1ps
// Testbench: pulse synchronizer (fast -> slow clock domain).
// clk_fast: period 10 ns, posedges at 5, 15, 25, ...   clk_slow: period 100 ns, posedges at 50, 150, 250, ...
// (every slow edge falls exactly midway between two fast edges, so the two clocks never have coincident edges)
// Single-cycle data_in pulses are applied at all 10 phases of clk_fast relative to clk_slow, spaced
// far enough apart (>= 8 slow cycles) that the pulses never interact; resets are applied asynchronously
// (also while data_out is high / while a pulse is in flight); data_in held high for two fast cycles (level
// sampling => the flag toggles twice and no pulse reaches the slow domain) is checked at safe phases only.
module tb;
    reg clk_fast = 0;
    reg clk_slow = 0;
    always #5  clk_fast = ~clk_fast;
    always #50 clk_slow = ~clk_slow;

    reg  rst_n;
    reg  data_in;
    wire out_ref, out_dut;

    RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref));
    TopModule dut_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (out_ref !== out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b data_in=%b exp=%b got=%b", $time, rst_n, data_in, out_ref, out_dut);
                end
            end
        end
    end

    // n fast posedges later, +2 ns
    task fcyc(input integer n);
        begin
            repeat (n) @(posedge clk_fast);
            #2;
        end
    endtask

    // single-cycle pulse: data_in high is sampled by the next fast posedge after the call (after n idle fast edges)
    task pulse1(input integer n);
        begin
            fcyc(n);
            data_in = 1'b1;
            fcyc(1);
            data_in = 1'b0;
        end
    endtask

    // two consecutive fast cycles with data_in high
    task pulse2(input integer n);
        begin
            fcyc(n);
            data_in = 1'b1;
            fcyc(2);
            data_in = 1'b0;
        end
    endtask

    // async reset applied at absolute offset (ns) after a fast posedge, held for w ns
    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            @(posedge clk_fast);
            #off;
            rst_n = 1'b0;
            if (((off + ww) % 5) == 0) ww = ww + 1;   // release never on a fast edge (5 mod 10) or slow edge (0 mod 10)
            #ww;
            rst_n = 1'b1;
        end
    endtask

    integer i, k, ph;
    reg [31:0] lfsr;
    initial begin
        rst_n   = 1'b0;
        data_in = 1'b0;
        lfsr    = 32'hC0FFEE11;
        #260;                      // reset held across several edges of both clocks
        chk = 1;
        #3;
        rst_n = 1'b1;              // release at t=263
        fcyc(120);
        // phase sweep: spacing of 81 fast cycles advances the pulse phase by 1 fast cycle each time
        for (i = 0; i < 30; i = i + 1) begin
            pulse1(i == 0 ? 3 : 80);
        end
        fcyc(120);
        // phase sweep with spacing 87 (different order), each pulse followed by a long quiet period
        for (i = 0; i < 20; i = i + 1) begin
            pulse1(i == 0 ? 7 : 86);
        end
        fcyc(120);
        // level sampling: two consecutive high samples (flag toggles twice) at safe phases only.
        // find a phase where the first sample is not the fast edge just before a slow edge (t%100 != 45).
        for (i = 0; i < 6; i = i + 1) begin
            fcyc(120);
            // wait until the next fast posedge is at 5 + 10*m with m in 0..3 (time%100 in 5..35)
            while (!(((($time + 3) % 100) >= 5) && ((($time + 3) % 100) <= 35))) fcyc(1);
            data_in = 1'b1;
            fcyc(2);
            data_in = 1'b0;
        end
        fcyc(120);
        // single pulse after the double ones must still work (flag parity restored)
        pulse1(5);
        fcyc(120);
        // reset while data_out is high: pulse, then reset ~ 2 slow cycles + 10 ns later
        for (k = 0; k < 6; k = k + 1) begin
            pulse1(2 + k * 3);
            // wait until data_out (reference) goes high, then 3*k+2 ns more
            while (out_ref !== 1'b1) #1;
            #(2 + 3 * k);
            rst_n = 1'b0;
            #(201 + 10 * k);
            rst_n = 1'b1;
            fcyc(100);
        end
        // reset while a pulse is in flight in the fast domain / sync chain (between sampling edge and S2)
        for (k = 0; k < 8; k = k + 1) begin
            fcyc(100 + k);
            data_in = 1'b1;
            fcyc(1);
            data_in = 1'b0;
            #(3 + 9 * k);               // somewhere inside the synchronisation window
            rst_n = 1'b0;
            #(305 + k);
            rst_n = 1'b1;
            fcyc(100);
            pulse1(3 + k);              // a fresh pulse right after must work normally
            fcyc(100);
        end
        // short reset pulses (shorter than a slow period) during quiet time
        for (k = 0; k < 6; k = k + 1) begin
            fcyc(30 + k);
            rst_pulse(1 + k, 3 + k);
            fcyc(100);
            pulse1(3);
            fcyc(100);
        end
        // random pulses with random spacing >= 8 slow cycles
        for (i = 0; i < 60; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            pulse1(80 + (lfsr[9:0] % 60));
        end
        fcyc(200);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
