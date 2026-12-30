`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic mode
);
    int longp;
    initial begin
        // Reset asserted at time 0, released mid-cycle
        rst_n <= 1'b0; mode <= 1'b1;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;

        // Count up through two 9->0 wrap-arounds
        repeat (25) @(posedge clk);
        // Count down through two 0->9 wrap-arounds
        @(posedge clk) mode <= 1'b0;
        repeat (25) @(posedge clk);
        // Toggle mode every cycle (oscillates around the current value)
        repeat (12) @(posedge clk) mode <= ~mode;
        // Count down to 0, then oscillate around 0 (0->1->0->9->0 ...)
        @(posedge clk) mode <= 1'b0;
        repeat (12) @(posedge clk);
        repeat (6) @(posedge clk) mode <= ~mode;
        repeat (4) @(posedge clk) mode <= 1'b0;
        repeat (4) @(posedge clk) mode <= 1'b1;
        // Oscillate around 9 (9->0->9->8->9 ...)
        @(posedge clk) mode <= 1'b1;
        repeat (6) @(posedge clk) mode <= ~mode;

        // Asynchronous reset asserted/released between clock edges (mode down: from 0 -> 9)
        @(posedge clk) mode <= 1'b1;
        repeat (5) @(posedge clk);
        #2 rst_n <= 1'b0;
        @(posedge clk) mode <= 1'b0;
        #3 rst_n <= 1'b1;
        repeat (6) @(posedge clk);
        // Short asynchronous pulse covering no rising edge
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
        repeat (6) @(posedge clk);
        // Reset spanning a rising edge, released at negedge
        @(negedge clk) rst_n <= 1'b0;
        @(negedge clk) rst_n <= 1'b1;
        repeat (4) @(posedge clk);

        // Random section: mode with runs, occasional async resets
        repeat (1500) @(posedge clk) begin
            if ($urandom % 4 == 0) mode <= $urandom;
            if ($urandom % 150 == 0) begin
                longp = $urandom & 1;
                #2 rst_n <= 1'b0;
                if (longp) begin @(posedge clk); #3 rst_n <= 1'b1; end
                else #4 rst_n <= 1'b1;
            end
        end
        repeat (300) @(posedge clk) mode <= $urandom;

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_number;
        int errortime_number;
        int errors_zero;
        int errortime_zero;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       mode;
    logic [3:0] number_ref, number_dut;
    logic       zero_ref, zero_dut;

    stimulus_gen stim1 (.clk, .rst_n, .mode);
    RefModule good1 (.clk, .rst_n, .mode, .number(number_ref), .zero(zero_ref));
    TopModule top_module1 (.clk, .rst_n, .mode, .number(number_dut), .zero(zero_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { number_ref, zero_ref } ===
                      ( { number_ref, zero_ref } ^ { number_dut, zero_dut } ^ { number_ref, zero_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin
            if (stats1.errors_number == 0) stats1.errortime_number = $time;
            stats1.errors_number++;
        end
        if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
            if (stats1.errors_zero == 0) stats1.errortime_zero = $time;
            stats1.errors_zero++;
        end
        #1;
    end

    final begin
        if (stats1.errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", stats1.errors_number, stats1.errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (stats1.errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", stats1.errors_zero, stats1.errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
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
