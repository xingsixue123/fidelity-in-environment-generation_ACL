`timescale 1ns/1ps
// Pulse synchronizer testbench.
// clk_fast: period 10 (posedges at 5,15,...).  clk_slow: period 100, rising edge always `dslow` ns after every 10th fast
// rising edge (dslow is changed only while rst_n is low, giving several fixed phase offsets between the two clocks, never
// coincident edges).  data_in / rst_n change 1 ns after a fast posedge (or at explicit mid-cycle times for async reset tests).
module tb;
    reg clk_fast = 0;
    always #5 clk_fast = ~clk_fast;

    // slow clock derived from the fast clock count: rises dslow ns after fast edge #10k, falls dslow ns after fast edge #10k+5
    reg clk_slow = 0;
    integer fcnt = 0;
    real    dslow = 3.0;
    always @(posedge clk_fast) begin
        fcnt = fcnt + 1;
        if (fcnt % 10 == 0)      begin #(dslow) clk_slow = 1; end
        else if (fcnt % 10 == 5) begin #(dslow) clk_slow = 0; end
    end

    reg rst_n = 1'b1;
    reg data_in = 1'b0;
    wire out_ref, out_dut;

    RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref));
    TopModule dut_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (out_ref !== out_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d data_out ref=%b dut=%b", $time, tag, out_ref, out_dut);
            end
        end
    endtask

    // sampling: 4 ns and 9 ns after every fast posedge (slow edges are at +2,+3,+6,+7,+8 -> never coincident),
    // and 1 ns after every slow posedge / negedge
    always @(posedge clk_fast) begin
        #4 check(1);
        #5 check(2);
    end
    always @(posedge clk_slow) begin #1 check(3); #48 check(4); end
    always @(negedge clk_slow) begin #1 check(5); end

    // ---------------------------------------------------------------- helpers
    // advance to 1 ns after the next fast posedge
    task automatic fe; begin @(posedge clk_fast); #1; end endtask
    task automatic idle(input integer n); begin repeat (n) fe; end endtask

    // drive data_in high on w consecutive fast edges, the first of which has phase p (= fcnt%10 after that edge)
    task automatic send(input integer p, input integer w);
        begin
            while (((fcnt + 1) % 10) != p) fe;
            data_in = 1'b1;
            repeat (w) fe;
            data_in = 1'b0;
        end
    endtask

    // asynchronous reset: assert 2 ns after a fast posedge, hold for n fast edges, release 1 ns after a fast posedge
    task automatic rst_hold(input integer n);
        begin
            #1 rst_n = 1'b0;          // +2
            #0.5 check(10);
            repeat (n) fe;            // n edges seen while low (+1 after the n-th)
            rst_n = 1'b1;
            #0.5 check(11);
        end
    endtask
    // reset glitch that does not span any fast or slow posedge: low from +2.0 to +3.4 (no clock edge in between)
    task automatic rst_glitch;
        begin
            #1 rst_n = 1'b0;
            #0.4 check(12);
            #1.0 rst_n = 1'b1;
            #0.4 check(13);
        end
    endtask

    integer i, j, k, p, w, g, n;
    reg [31:0] r;
    integer dl [0:4];

    initial begin
        dl[0] = 3; dl[1] = 7; dl[2] = 2; dl[3] = 8; dl[4] = 6;
        #1 rst_n = 1'b0;                 // real falling edge at t=1
        // ---------------- epochs with different slow-clock phase offsets
        for (k = 0; k < 5; k = k + 1) begin
            // reset phase: change the slow clock offset while in reset, drive data_in during reset (must be ignored)
            rst_n = 1'b0;
            idle(3);
            dslow = dl[k];
            idle(12);
            data_in = 1'b1; idle(2); data_in = 1'b0; idle(3);
            data_in = 1'b1; idle(1); data_in = 1'b0; idle(25);
            rst_n = 1'b1;
            idle(30);
            // every sampling phase p (0..9), single-cycle pulses, spacing >= 40 fast cycles
            for (p = 0; p < 10; p = p + 1) begin
                for (j = 0; j < 3; j = j + 1) begin
                    send(p, 1);
                    idle(40 + (j * 7 + p * 3 + k) % 25);
                end
            end
            // wide data_in (level sampled: every high edge toggles the flag)
            for (p = 0; p < 10; p = p + 1) begin
                send(p, 2); idle(40 + p);
                send(p, 3); idle(45 + p);
                send(p, 4); idle(50);
            end
            // reset in flight: pulse then reset k cycles later (before the output, during it, after it)
            for (i = 0; i < 40; i = i + 1) begin
                send((i + k) % 10, 1);
                idle(i);
                if ((i % 4) == 3) begin
                    rst_glitch;
                end else begin
                    rst_hold(1 + (i % 3));
                end
                idle(30);
                if ((i % 5) == 0) begin send((i + 3) % 10, 1); idle(60); end
                else idle(40);
            end
        end
        // ---------------- long random run with default offset, random pulses (widths mostly 1) and random resets
        rst_n = 1'b0; idle(3); dslow = 3; idle(7); rst_n = 1'b1; idle(30);
        for (n = 0; n < 220; n = n + 1) begin
            r = $urandom;
            w = (r[3:0] < 12) ? 1 : (r[3:0] < 15) ? 2 : 3;
            send($urandom % 10, w);
            g = 40 + ($urandom % 80);
            if ((r[15:8] % 17) == 0) begin
                // reset somewhere in the gap
                idle($urandom % 30);
                if (r[16]) rst_glitch; else rst_hold(1 + ($urandom % 3));
                idle(40);
            end else begin
                idle(g);
            end
        end
        idle(60);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #50000000; $display("TIMEOUT"); $finish; end
endmodule
