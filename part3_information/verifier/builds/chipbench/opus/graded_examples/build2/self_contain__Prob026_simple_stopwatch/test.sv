`timescale 1 ps/1 ps

// Stopwatch: second 1..60, minute 0..60, pauses at minute 60.
// Clock period 10 (posedges at 5+10k); outputs compared at every negedge and 1 unit before every posedge.
// The run goes through a full 60-minute count (3601 edges) and keeps the paused
// state for a while, with asynchronous resets: initial reset, mid-run resets
// asserted between a posedge and the next negedge (checked while low), short
// rst_n pulses containing no clock edge, a reset in the paused state followed
// by a second full count.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire [5:0] second_ref, second_dut, minute_ref, minute_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_s = 0, errortime_s = 0, errors_m = 0, errortime_m = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if ({second_ref, minute_ref} !== ({second_ref, minute_ref} ^ {second_dut, minute_dut} ^ {second_ref, minute_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (second_ref !== (second_ref ^ second_dut ^ second_ref)) begin
            if (errors_s == 0) errortime_s = $time;
            errors_s++;
        end
        if (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref)) begin
            if (errors_m == 0) errortime_m = $time;
            errors_m++;
        end
    end

    // reset asserted 2 time units after a posedge (sampled at the following negedge)
    task automatic async_reset(input int cycles);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) @(posedge clk);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0;
        #23 rst_n = 1'b1;
        repeat (150) @(posedge clk);
        async_reset(2);
        repeat (75) @(posedge clk);
        short_pulse();
        repeat (130) @(posedge clk);
        short_pulse();
        // full run to the pause and beyond
        repeat (3700) @(posedge clk);
        // reset in the paused state, then count again to the pause
        async_reset(1);
        repeat (3650) @(posedge clk);
        short_pulse();
        repeat (3650) @(posedge clk);
        // a few random resets
        repeat (20) begin
            repeat ($urandom_range(1, 200)) @(posedge clk);
            if ($urandom_range(0, 1)) short_pulse(); else async_reset($urandom_range(0, 3));
        end
        repeat (10) @(posedge clk);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors_s) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", errors_s, errortime_s);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (errors_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", errors_m, errortime_m);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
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
