`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic pass_request;
    wire [7:0] clock_ref;
    wire [7:0] clock_dut;
    wire red_ref;
    wire red_dut;
    wire yellow_ref;
    wire yellow_dut;
    wire green_ref;
    wire green_dut;

    task automatic run(input int n, input int pp);
        repeat (n) @(posedge clk) pass_request <= ($urandom_range(0, 999) < pp);
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_clock = 0;
    int errortime_clock = 0;
    int errors_red = 0;
    int errortime_red = 0;
    int errors_yellow = 0;
    int errortime_yellow = 0;
    int errors_green = 0;
    int errortime_green = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref)) begin
            if (errors_clock == 0) errortime_clock = $time;
            errors_clock++;
            mm = 1;
        end
        if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
            if (errors_red == 0) errortime_red = $time;
            errors_red++;
            mm = 1;
        end
        if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
            if (errors_yellow == 0) errortime_yellow = $time;
            errors_yellow++;
            mm = 1;
        end
        if (green_ref !== (green_ref ^ green_dut ^ green_ref)) begin
            if (errors_green == 0) errortime_green = $time;
            errors_green++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; pass_request = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) pass_request <= 1;
        @(posedge clk) pass_request <= 0;
        #2 rst_n = 1;
        run(170, 0);                         // two full undisturbed cycles
        // requests during green at several remaining times (>10, =11, =10, <10)
        run(30, 0);
        @(posedge clk) pass_request <= 1;
        @(posedge clk) pass_request <= 0;
        run(60, 0);
        run(400, 15);
        run(300, 60);
        // request held high for a long time
        @(posedge clk) pass_request <= 1;
        repeat (200) @(posedge clk);
        @(posedge clk) pass_request <= 0;
        // asynchronous reset in mid-run (during green)
        run(30, 0);
        #2 rst_n = 0;
        repeat (2) @(posedge clk) pass_request <= $urandom;
        @(posedge clk) pass_request <= 0;
        @(negedge clk); #2 rst_n = 1;
        run(250, 10);
        #1 $finish;
    end

    final begin
        if (errors_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", errors_clock, errortime_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", errors_green, errortime_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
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
