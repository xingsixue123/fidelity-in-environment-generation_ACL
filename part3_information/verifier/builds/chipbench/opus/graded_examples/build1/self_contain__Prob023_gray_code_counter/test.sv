`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n
);
    int k;

    initial begin
        // Reset asserted at time 0, released at a posedge after 2 cycles
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        // Run through more than two full 16-value cycles (wrap-around)
        repeat (70) @(posedge clk);

        // Asynchronous reset asserted mid-cycle (after an odd number of edges),
        // released mid-cycle (between negedge and posedge)
        repeat (7) @(posedge clk);
        #2 rst_n <= 1'b0;
        @(negedge clk); #3 rst_n <= 1'b1;
        repeat (40) @(posedge clk);

        // Asynchronous reset after an even number of edges, asserted after a
        // negedge, held across a posedge, released after the posedge
        repeat (6) @(posedge clk);
        @(negedge clk); #2 rst_n <= 1'b0;
        @(posedge clk); #2 rst_n <= 1'b1;
        repeat (40) @(posedge clk);

        // Short reset pulse that covers no clock edge
        repeat (9) @(posedge clk);
        #1 rst_n <= 1'b0;
        #2 rst_n <= 1'b1;
        repeat (40) @(posedge clk);

        // Reset asserted/released synchronously at posedges
        repeat (12) @(posedge clk);
        rst_n <= 1'b0;
        repeat (3) @(posedge clk);
        rst_n <= 1'b1;
        repeat (40) @(posedge clk);

        // Long random section with occasional off-edge reset pulses
        repeat (1200) begin
            @(posedge clk);
            if (($urandom % 45) == 0) begin
                #($urandom_range(1, 2)) rst_n <= 1'b0;
                k = $urandom_range(0, 3);
                if (k == 0) #1 rst_n <= 1'b1;
                else begin
                    repeat (k) @(clk);
                    #($urandom_range(1, 3)) rst_n <= 1'b1;
                end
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
        int errors_gray_out;
        int errortime_gray_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [3:0] gray_out_ref, gray_out_dut;

    stimulus_gen stim1 (.clk, .rst_n);
    RefModule good1       (.clk(clk), .rst_n(rst_n), .gray_out(gray_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { gray_out_ref } === ( { gray_out_ref } ^ { gray_out_dut } ^ { gray_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (gray_out_ref !== (gray_out_ref ^ gray_out_dut ^ gray_out_ref)) begin
            if (stats1.errors_gray_out == 0) stats1.errortime_gray_out = $time;
            stats1.errors_gray_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_gray_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", stats1.errors_gray_out, stats1.errortime_gray_out);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");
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
