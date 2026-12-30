`timescale 1ns/1ps

// Testbench skeleton:
//  * clk rising edges at 5, 15, 25 ... ns (period 10 ns).
//  * stimulus is applied 1 ns after a rising edge (asynchronous resets also at other offsets).
//  * outputs are compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (right after the edge,
//    after the stimulus change, after the falling edge, just before the next rising edge).
//    A reference bit that is X matches anything; otherwise the DUT bit must be identical (===).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg [1:0] wave_choice;
    wire [4:0] wave_ref;
    wire [4:0] wave_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    integer errors = 0, samples = 0;
    integer err_wave = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        if (^r !== 1'bx) bad_bits = (r !== d);      // fast path: reference has no X/Z bit
        else
            for (int i = 0; i < w; i++)
                if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(wave_ref, wave_dut, 5)) begin e = 1'b1; err_wave++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // reset was asserted at 2 ns (asynchronously): the reset values must be visible before the first clock edge
    initial begin #4.5; check(); end

    // ---------------- helpers ----------------
    reg [31:0] rs = 32'h1BADC0DE;
    function automatic [31:0] rnd(input int unused);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // asynchronous reset pulse: start d ns after the current time, hold h ns, then re-synchronise to clk+1
    task automatic rst_pulse(input real d, input real h);
        begin
            #(d); rst_n = 1'b0;
            #(h); rst_n = 1'b1;
            @(posedge clk); #1;
        end
    endtask

    integer k, j;
    reg [31:0] r;
    task automatic wc(input [1:0] c, input int n);
        begin
            wave_choice = c;
            cyc(n);
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        wave_choice = 2'd0;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;

        // square wave from reset release: holds 0 for 9 edges, 20 on the 10th edge, 0 on the 20th ...
        wc(2'd0, 95);
        // sawtooth: from 20 (square) continues
        wc(2'd1, 50);
        wc(2'd2, 120);
        wc(2'd1, 45);
        // square selected at various current values (from the sawtooth / triangle)
        for (k = 0; k < 12; k = k + 1) begin
            wc((k % 2) ? 2'd1 : 2'd2, 3 + 5 * k);
            wc(2'd0, 11 + 3 * k);
        end
        wc(2'd0, 70);
        // square from 20, from 0
        wc(2'd1, 20);            // wave = 20
        wc(2'd0, 45);
        wc(2'd1, 21);            // wave = 0 (wrapped) -> 0
        wc(2'd0, 45);
        // triangle: counts down to 0 first, then 0..20..0
        wc(2'd1, 17);
        wc(2'd2, 100);
        wc(2'd1, 5);
        wc(2'd2, 60);            // leaves in the up phase or down phase, counts down on re-selection
        wc(2'd1, 3);
        wc(2'd2, 7);
        wc(2'd1, 1);
        wc(2'd2, 30);
        wc(2'd0, 2);
        wc(2'd2, 55);
        // triangle selected while wave == 0 (counts up straight away)
        wc(2'd1, 21); wc(2'd2, 50);
        // asynchronous reset at several offsets in the three modes
        for (j = 0; j < 3; j = j + 1) begin
            wave_choice = j;
            cyc(25 + 7 * j);
            rst_pulse(2.0, 3.0);
            cyc(33);
            rst_pulse(3.3, 14.0);
            cyc(12);
        end
        // reset with square selected: first 9 edges after reset keep 0
        wave_choice = 2'd0; rst_pulse(2.0, 3.0); cyc(60);
        wave_choice = 2'd1; rst_pulse(2.0, 3.0); cyc(25);
        wave_choice = 2'd2; rst_pulse(2.0, 3.0); cyc(50);
        // random section (wave_choice 3 is never applied)
        for (k = 0; k < 900; k = k + 1) begin
            r = rnd(0);
            wave_choice = (r[5:4] == 2'd3) ? r[1:0] % 3 : r[5:4];
            j = (r[8:6] == 0) ? (1 + rnd(0) % 60) : (1 + rnd(0) % 12);
            if (r[15:9] == 0) rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24));
            else cyc(j);
        end
        // long runs
        wc(2'd0, 200);
        wc(2'd1, 200);
        wc(2'd2, 200);

        $finish;
    end

    final begin
        if (err_wave) $display("Hint: Output 'wave' has %0d mismatching samples.", err_wave); else $display("Hint: Output 'wave' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
