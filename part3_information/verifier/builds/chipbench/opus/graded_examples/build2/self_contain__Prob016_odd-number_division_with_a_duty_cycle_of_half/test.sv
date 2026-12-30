`timescale 1 ps/1 ps

// 7:1 divider with 50% duty cycle. clk_in period 10 (posedges at 5,15,...).
// clk_out7 is compared twice per clk_in cycle, 2 time units after each clk_in
// edge (race free, so both the posedge- and the negedge-generated transitions and
// the exact phase are checked: high from the negedge in the counter==3 cycle to
// the posedge ending the counter==6 cycle, counter starting at 0 after reset).
// rst is active low (not specified asynchronous): it is asserted/released 1 time
// unit after clock edges, and samples are skipped while rst is low until both a
// posedge and a negedge of clk_in have occurred inside the reset.
module tb();

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    wire  out_ref, out_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.rst(rst), .clk_in(clk_in), .clk_out7(out_ref));
    TopModule top_module1 (.rst(rst), .clk_in(clk_in), .clk_out7(out_dut));

    bit seen_p = 0, seen_n = 0;
    always @(posedge clk_in) if (!rst) seen_p = 1;
    always @(negedge clk_in) if (!rst) seen_n = 1;
    always @(posedge rst) begin seen_p = 0; seen_n = 0; end

    task automatic sample;
        if (rst || (seen_p && seen_n)) begin
            samples++;
            if (out_ref !== (out_ref ^ out_dut ^ out_ref)) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
        end
    endtask
    always @(posedge clk_in) #2 sample();
    always @(negedge clk_in) #2 sample();

    task automatic reset_after_pos(input int cycles, input bit rel_after_neg);
        @(posedge clk_in); #1 rst = 0;
        repeat (cycles) @(posedge clk_in);
        if (rel_after_neg) @(negedge clk_in);
        #1 rst = 1;
    endtask

    initial begin
        rst = 0;
        repeat (3) @(posedge clk_in);
        #1 rst = 1;
        repeat (60) @(posedge clk_in);
        // resets at every phase of the output, released after either edge
        for (int k = 0; k < 14; k++) begin
            repeat (k + 1) @(posedge clk_in);
            reset_after_pos(2 + k % 2, k[0]);
            repeat (25) @(posedge clk_in);
        end
        repeat (300) @(posedge clk_in);
        repeat (20) begin
            repeat ($urandom_range(1, 30)) @(posedge clk_in);
            reset_after_pos($urandom_range(1, 4), $urandom);
        end
        repeat (60) @(posedge clk_in);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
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
