`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    wire [5:0] second_ref;
    wire [5:0] second_dut;
    wire [5:0] minute_ref;
    wire [5:0] minute_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_second = 0;
    int errortime_second = 0;
    int errors_minute = 0;
    int errortime_minute = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (second_ref !== (second_ref ^ second_dut ^ second_ref)) begin
            if (errors_second == 0) errortime_second = $time;
            errors_second++;
            mm = 1;
        end
        if (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref)) begin
            if (errors_minute == 0) errortime_minute = $time;
            errors_minute++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1;
        #1 rst_n = 0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1;
        repeat (130) @(posedge clk);
        #2 rst_n = 0;                        // asynchronous reset in mid-run
        @(negedge clk); #2 rst_n = 1;
        repeat (3700) @(posedge clk);        // minute reaches 60 and the stopwatch stays paused
        #2 rst_n = 0;
        @(posedge clk); #2 rst_n = 1;
        repeat (200) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", errors_second, errortime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (errors_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", errors_minute, errortime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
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
