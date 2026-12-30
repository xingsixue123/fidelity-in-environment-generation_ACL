`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n
);
    int longp;
    initial begin
        // Reset asserted at time 0, released mid-cycle
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;

        // Several full cycles of the 8-state sequence
        repeat (30) @(posedge clk);

        // Asynchronous reset asserted/released between clock edges, at every phase of the sequence
        for (int k = 0; k < 8; k++) begin
            repeat (k + 3) @(posedge clk);
            #2 rst_n <= 1'b0;
            @(posedge clk);
            #3 rst_n <= 1'b1;
        end
        // Short asynchronous pulses covering no rising edge
        for (int k = 0; k < 8; k++) begin
            repeat (k + 2) @(posedge clk);
            #2 rst_n <= 1'b0;
            #5 rst_n <= 1'b1;
        end
        // Reset spanning a rising edge, released at negedge
        repeat (5) @(posedge clk);
        @(negedge clk) rst_n <= 1'b0;
        @(negedge clk) rst_n <= 1'b1;
        repeat (20) @(posedge clk);

        // Random section with occasional asynchronous resets
        repeat (600) @(posedge clk) begin
            if ($urandom % 25 == 0) begin
                longp = $urandom & 1;
                #2 rst_n <= 1'b0;
                if (longp) begin @(posedge clk); #3 rst_n <= 1'b1; end
                else #4 rst_n <= 1'b1;
            end
        end

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_Q;
        int errortime_Q;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [3:0] Q_ref, Q_dut;

    stimulus_gen stim1 (.clk, .rst_n);
    RefModule good1 (.clk, .rst_n, .Q(Q_ref));
    TopModule top_module1 (.clk, .rst_n, .Q(Q_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { Q_ref } === ( { Q_ref } ^ { Q_dut } ^ { Q_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (Q_ref !== (Q_ref ^ Q_dut ^ Q_ref)) begin
            if (stats1.errors_Q == 0) stats1.errortime_Q = $time;
            stats1.errors_Q++;
        end
        #1;
    end

    final begin
        if (stats1.errors_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", stats1.errors_Q, stats1.errortime_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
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
