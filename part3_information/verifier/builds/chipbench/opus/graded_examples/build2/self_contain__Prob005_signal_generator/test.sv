`timescale 1 ps/1 ps

// Signal generator (square / sawtooth / triangle, values 0..20).
// Clock period 10 (posedges at 5,15,...). wave is compared at every negedge, 1 time unit before every posedge, and
// right after asynchronous reset assertions. wave_choice is changed 1 time unit
// after a negedge (sampled by the next posedge), so the testbench can look at the
// current wave value when choosing the next selection:
//  - wave_choice = 3 (unspecified) is never applied;
//  - square is never newly selected while wave == 20 (the prompt is ambiguous about
//    whether the hold phase is followed by 20 or by 0 in that case).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [1:0] wave_choice;
    wire  [4:0] wave_ref, wave_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    task automatic sample();
        samples++;
        if (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    // select waveform c (applied for n clock edges); returns 1 time unit after a negedge
    task automatic sel(input logic [1:0] c, input int n);
        if (c == 2'd0 && wave_choice != 2'd0 && wave_ref == 5'd20) c = 2'd2;  // avoid ambiguous case
        wave_choice = c;
        repeat (n) begin @(negedge clk); #1; end
    endtask

    task automatic long_reset(input int cycles);
        @(posedge clk); #2 rst_n = 0;
        #1 sample();
        repeat (cycles) @(posedge clk);
        @(negedge clk); #1 rst_n = 1;
    endtask

    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #1 sample(); #1 rst_n = 1;
        @(negedge clk); #1;
    endtask

    initial begin
        rst_n = 0; wave_choice = 2'd0;
        repeat (2) @(posedge clk);
        @(negedge clk); #1 rst_n = 1;
        // square from reset: 0 for 10, 20 for 10, 0 for 10 ...
        sel(0, 65);
        // sawtooth from reset
        long_reset(2); sel(1, 50);
        // triangle from reset (counts up straight away)
        long_reset(1); sel(2, 70);
        // triangle selected in the middle of a sawtooth ramp: counts down first
        sel(1, 7); sel(2, 30);
        // sawtooth selected in the middle of a triangle descent / ascent
        sel(2, 15); sel(1, 25); sel(2, 3); sel(1, 4);
        // square selected at a non-zero, non-20 value: hold 10, then 20, 0, ...
        sel(1, 5); sel(0, 45);
        // square selected at 0
        sel(1, 21); sel(0, 25);
        // switching away from square during its high phase / low phase and back
        sel(0, 14); sel(1, 3); sel(0, 30); sel(2, 2); sel(0, 13); sel(2, 5); sel(0, 22);
        // triangle selected when wave is 20 (counts down), and at 0 (counts up)
        sel(1, 20); sel(2, 25);
        sel(1, 21); sel(2, 10);
        // reselection after 1 cycle
        sel(2, 6); sel(1, 1); sel(2, 6); sel(0, 1); sel(2, 8); sel(0, 1); sel(1, 3);
        // asynchronous resets in the middle of a waveform
        sel(1, 9); long_reset(1); sel(1, 12);
        sel(2, 9); pulse_reset(); sel(2, 12);
        sel(0, 15); pulse_reset(); sel(0, 25);
        // random selections and durations
        for (int n = 0; n < 250; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 3) long_reset($urandom_range(1, 3));
            else if (r < 6) pulse_reset();
            else if (r < 60) sel($urandom_range(0, 2), $urandom_range(1, 12));
            else sel($urandom_range(0, 2), $urandom_range(13, 50));
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
