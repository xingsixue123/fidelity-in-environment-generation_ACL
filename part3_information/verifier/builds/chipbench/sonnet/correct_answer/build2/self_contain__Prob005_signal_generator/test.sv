`timescale 1ns/1ps
// Testbench: signal generator. Per cycle (rel. to posedge): +2 sample A, +3 stimulus, +7 sample B.
// wave_choice==3 is never applied; selecting the square wave while wave==20 is never applied
// (the prompt does not say whether the hold value 20 then toggles to 0 or stays 20).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [1:0] wave_choice;
    wire [4:0] wave_ref, wave_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (wave_ref !== wave_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b sel=%0d ref=%0d dut=%0d", $time, rst_n, wave_choice, wave_ref, wave_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h2545F491;
    function [31:0] rnd(input integer d);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // select waveform c and run n clocks; (re)selecting the square wave is postponed while wave==20
    task automatic sel(input [1:0] c, input integer n);
        begin
            if (c == 2'd0 && wave_choice != 2'd0)
                while (wave_ref === 5'd20) step(1);
            wave_choice = c;
            step(n);
        end
    endtask

    // asynchronous reset: assert in the middle of a cycle, hold across 'edges' clock edges, release, optionally new selection
    task automatic do_reset(input integer edges, input [1:0] c_after);
        begin
            rst_n = 1'b0;
            step(edges);
            wave_choice = c_after;
            rst_n = 1'b1;
        end
    endtask

    task automatic glitch(input [1:0] c_after);   // reset pulse that contains no clock edge
        begin
            rst_n = 1'b0; #1; rst_n = 1'b1;
            wave_choice = c_after;
        end
    endtask

    integer i, k, n, c, r;
    initial begin
        rst_n = 1'b0; wave_choice = 2'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;
        step(75);                       // square from reset release: 10 hold, 10 high, 10 low ...
        do_reset(2, 2'd1);  step(50);   // release with sawtooth
        do_reset(1, 2'd2);  step(100);  // release with triangle
        do_reset(3, 2'd0);  step(45);   // release with square
        // reset in the middle of a square period (hold counter must restart)
        step(7); do_reset(1, 2'd0); step(45);
        step(16); do_reset(1, 2'd0); step(45);
        // reset at various phases of the sawtooth / triangle, with other selections after release
        do_reset(1, 2'd1); step(13); do_reset(2, 2'd2); step(27); do_reset(1, 2'd2); step(63);
        do_reset(1, 2'd1); step(8); do_reset(1, 2'd0); step(33);
        // reset pulse without clock edge (asynchronous reset must still clear wave)
        step(5); glitch(2'd0); step(33);
        sel(2'd1, 11); glitch(2'd1); step(25);
        sel(2'd2, 33); glitch(2'd2); step(25);

        // ---- directed switching ----
        do_reset(1, 2'd1);
        sel(2'd1, 20); sel(2'd2, 45);                 // sawtooth reaches 20 -> triangle selected later
        do_reset(1, 2'd1); step(19);                  // wave == 19
        sel(2'd2, 1);                                 // select triangle exactly at wave=19 -> 20 -> 19
        step(30);
        do_reset(1, 2'd1); step(20);                  // wave == 20 now (sawtooth)
        while (wave_ref !== 5'd20) step(1);
        sel(2'd2, 30);                                // triangle selected at wave==20: counts down
        sel(2'd1, 7);  sel(2'd2, 12);                 // triangle mid-way (down) -> sawtooth -> triangle
        sel(2'd1, 5);  sel(2'd2, 25);
        while (wave_ref !== 5'd10) step(1);           // triangle going up through 10 (or down) ...
        sel(2'd1, 4);  sel(2'd2, 30);                 // back to triangle: must count down
        sel(2'd0, 45);                                // square from triangle (value kept 10 clocks then 20)
        sel(2'd2, 26);                                // triangle selected at wave==20 or 0 depending on phase
        sel(2'd0, 3);  sel(2'd1, 3); sel(2'd0, 25);   // short dwell then back to square (restart of hold)
        sel(2'd1, 1);  sel(2'd0, 1); sel(2'd1, 1); sel(2'd0, 12);
        sel(2'd2, 1);  sel(2'd1, 1); sel(2'd2, 1); sel(2'd1, 1);
        sel(2'd0, 1);  sel(2'd2, 1); sel(2'd0, 1); sel(2'd2, 1); sel(2'd1, 1); sel(2'd2, 30);
        // square selected exactly at the triangle bottom (wave==0)
        while (wave_ref !== 5'd0) step(1);
        sel(2'd0, 45);
        // square selected from sawtooth at various values
        for (i = 0; i < 6; i = i + 1) begin
            sel(2'd1, 3 + 3 * i);
            sel(2'd0, 23);
        end
        // triangle selected at 0 (counts up straight away) from square at 0
        while (wave_ref !== 5'd0) step(1);
        sel(2'd2, 45);
        // selection right after reset release
        do_reset(1, 2'd0); sel(2'd1, 8); sel(2'd2, 8); sel(2'd0, 25);
        do_reset(2, 2'd2); sel(2'd0, 3); sel(2'd1, 30);

        // ---- random switching with occasional resets ----
        for (i = 0; i < 700; i = i + 1) begin
            c = rnd(0) % 3;
            k = rnd(0) % 4;
            n = (k == 0) ? 1 + (rnd(0) % 60) : 1 + (rnd(0) % 14);
            r = rnd(0) % 100;
            if (r < 3)      begin do_reset(1 + (rnd(0) % 3), rnd(0) % 3); step(1 + rnd(0) % 20); end
            else if (r < 4) begin glitch(rnd(0) % 3); step(1 + rnd(0) % 20); end
            else            sel(c, n);
        end
        step(5);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
