`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n
);
    initial begin
        // Reset asserted at time 0, released mid-cycle (away from the posedge)
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;

        // Count for a while (several minute roll-overs)
        repeat (200) @(posedge clk);

        // Asynchronous reset asserted and released between clock edges
        #2 rst_n <= 1'b0;
        @(posedge clk);
        #3 rst_n <= 1'b1;

        // Run until the stopwatch reaches 60 minutes and pauses, then stay paused
        repeat (3700) @(posedge clk);

        // Short asynchronous reset pulse that covers no rising edge (while paused)
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
        repeat (130) @(posedge clk);

        // Synchronous-looking reset pulse spanning one rising edge
        @(negedge clk) rst_n <= 1'b0;
        @(negedge clk) rst_n <= 1'b1;
        repeat (75) @(posedge clk);

        // Short asynchronous pulse right in the middle of normal counting
        #3 rst_n <= 1'b0;
        #4 rst_n <= 1'b1;
        repeat (3700) @(posedge clk);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_second;
        int errortime_second;
        int errors_minute;
        int errortime_minute;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [5:0] second_ref, second_dut;
    logic [5:0] minute_ref, minute_dut;

    stimulus_gen stim1 (.clk, .rst_n);
    RefModule good1 (.clk, .rst_n, .second(second_ref), .minute(minute_ref));
    TopModule top_module1 (.clk, .rst_n, .second(second_dut), .minute(minute_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { second_ref, minute_ref } ===
                      ( { second_ref, minute_ref } ^ { second_dut, minute_dut } ^ { second_ref, minute_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (second_ref !== (second_ref ^ second_dut ^ second_ref)) begin
            if (stats1.errors_second == 0) stats1.errortime_second = $time;
            stats1.errors_second++;
        end
        if (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref)) begin
            if (stats1.errors_minute == 0) stats1.errortime_minute = $time;
            stats1.errors_minute++;
        end
        #1;
    end

    final begin
        if (stats1.errors_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", stats1.errors_second, stats1.errortime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (stats1.errors_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", stats1.errors_minute, stats1.errortime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
