`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst
);
    int k;

    initial begin
        // Active-low reset asserted at time 0, released at a posedge
        rst <= 1'b0;
        repeat (3) @(posedge clk);
        rst <= 1'b1;
        // long uninterrupted run: > 20 full 87-cycle sequences, so a wrong
        // sequence length (e.g. mod-88 cycle counter) drifts out of phase
        repeat (1800) @(posedge clk);

        // Async reset in the odd-period section, asserted after a posedge,
        // released between negedge and posedge
        repeat (50) @(posedge clk);
        #2 rst <= 1'b0;
        @(negedge clk); @(negedge clk); #3 rst <= 1'b1;
        repeat (200) @(posedge clk);

        // Async reset asserted after a negedge while clk_out is high,
        // released after a posedge
        repeat (2) @(posedge clk);
        @(negedge clk); #1 rst <= 1'b0;
        @(posedge clk); #2 rst <= 1'b1;
        repeat (120) @(posedge clk);

        // Short reset pulses covering no clock edge, at many phases
        for (int i = 0; i < 9; i++) begin
            repeat (13 + 7 * i) @(posedge clk);
            #1 rst <= 1'b0;
            #2 rst <= 1'b1;
            repeat (20 + 5 * i) @(negedge clk);
            #1 rst <= 1'b0;
            #2 rst <= 1'b1;
        end
        repeat (100) @(posedge clk);

        // Reset asserted/released at posedges
        repeat (30) @(posedge clk);
        rst <= 1'b0;
        repeat (2) @(posedge clk);
        rst <= 1'b1;
        repeat (180) @(posedge clk);

        // Long random section with occasional off-edge reset pulses
        repeat (3000) begin
            @(posedge clk);
            if (($urandom % 300) == 0) begin
                #($urandom_range(1, 2)) rst <= 1'b0;
                k = $urandom_range(0, 4);
                if (k == 0) #1 rst <= 1'b1;
                else begin
                    repeat (k) @(clk);
                    #($urandom_range(1, 3)) rst <= 1'b1;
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
        int errors_clk_out;
        int errortime_clk_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic clk_out_ref, clk_out_dut;

    stimulus_gen stim1 (.clk, .rst);
    RefModule good1       (.clk_in(clk), .rst(rst), .clk_out(clk_out_ref));
    TopModule top_module1 (.clk_in(clk), .rst(rst), .clk_out(clk_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { clk_out_ref } === ( { clk_out_ref } ^ { clk_out_dut } ^ { clk_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (clk_out_ref !== (clk_out_ref ^ clk_out_dut ^ clk_out_ref)) begin
            if (stats1.errors_clk_out == 0) stats1.errortime_clk_out = $time;
            stats1.errors_clk_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_clk_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", stats1.errors_clk_out, stats1.errortime_clk_out);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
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
