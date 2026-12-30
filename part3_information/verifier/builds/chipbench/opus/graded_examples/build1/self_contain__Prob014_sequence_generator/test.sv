`timescale 1 ps/1 ps

module stimulus_gen (
    input        clk,
    output logic rst_n
);
    initial begin
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        repeat (40) @(posedge clk);

        // Async reset asserted/deasserted mid-cycle at every phase of the 6-cycle sequence,
        // held across 0, 1 or 2 rising edges
        for (int ph = 0; ph < 6; ph++) begin
            for (int hold = 0; hold < 3; hold++) begin
                repeat (13 + ph) @(posedge clk);
                #2 rst_n = 1'b0;               // data must drop to 0 immediately
                repeat (hold) @(posedge clk);
                #4 rst_n = 1'b1;               // released between edges (+6 or +8 after an edge)
            end
        end
        repeat (20) @(posedge clk);
        // Very short pulse between two samples (no clock edge, no sample inside)
        #6 rst_n = 1'b0;
        #2 rst_n = 1'b1;
        repeat (17) @(posedge clk);
        // Reset asserted/deasserted right after clock edges
        rst_n <= 1'b0;
        @(posedge clk); rst_n <= 1'b1;
        repeat (9) @(posedge clk);
        #1 rst_n = 1'b0;
        @(posedge clk); @(posedge clk); #8 rst_n = 1'b1;
        // Random reset pulses
        repeat (30) begin
            repeat ($urandom_range(1, 20)) @(posedge clk);
            #($urandom_range(1, 3)) rst_n = 1'b0;
            repeat ($urandom_range(0, 2)) @(posedge clk);
            #($urandom_range(1, 3)) rst_n = 1'b1;
        end
        repeat (40) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_data;
        int errortime_data;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic data_ref, data_dut;

    stimulus_gen stim1 (.clk, .rst_n);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { data_ref } === ( { data_ref } ^ { data_dut } ^ { data_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (data_ref !== (data_ref ^ data_dut ^ data_ref)) begin
            if (stats1.errors_data == 0) stats1.errortime_data = $time;
            stats1.errors_data++;
        end
        #1;
    end

    final begin
        if (stats1.errors_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", stats1.errors_data, stats1.errortime_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");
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
