`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic [1:0] wave_choice;
    wire [4:0] wave_ref;
    wire [4:0] wave_dut;

    task automatic sel(input logic [1:0] w, input int n);
        @(posedge clk) wave_choice <= w;
        repeat (n - 1) @(posedge clk);
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_wave = 0;
    int errortime_wave = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref)) begin
            if (errors_wave == 0) errortime_wave = $time;
            errors_wave++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; wave_choice = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1;                       // square selected at reset release
        repeat (65) @(posedge clk);
        sel(1, 50);                         // sawtooth from the current value
        sel(2, 70);                         // triangle: down first
        sel(0, 45);                         // square from a ramp value
        sel(2, 30);                         // triangle from 20
        sel(1, 25);
        sel(0, 13);                         // square, leave while still holding
        sel(1, 8);
        sel(0, 25);                         // square: leave while 20
        sel(2, 50);
        sel(0, 40);                         // square, leave while 0 ...
        sel(2, 50);                         // ... triangle from 0 counts up at once
        sel(1, 30);
        sel(2, 3);
        sel(1, 3);
        sel(2, 25);
        // reset with the triangle selected: counts up from 0 at release
        @(posedge clk); #2 rst_n = 0;
        @(posedge clk) wave_choice <= 2;
        @(negedge clk); #2 rst_n = 1;
        repeat (60) @(posedge clk);
        // reset with the sawtooth selected
        @(posedge clk); #2 rst_n = 0;
        @(posedge clk) wave_choice <= 1;
        @(negedge clk); #2 rst_n = 1;
        repeat (30) @(posedge clk);
        // random selections
        repeat (60) begin
            logic [1:0] w;
            w = $urandom_range(0, 2);
            sel(w, $urandom_range(1, 45));
        end
        // reset in the middle of the square wave, square kept
        sel(0, 15);
        @(posedge clk); #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        repeat (50) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", errors_wave, errortime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
