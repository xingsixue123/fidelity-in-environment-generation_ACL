`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic data
);
    task automatic drive(input logic d);
        @(posedge clk) data <= d;
    endtask

    int k;

    initial begin
        // Reset asserted at time 0, released after 2 cycles
        rst <= 1'b0; data <= 1'b0;
        @(posedge clk); data <= 1'b1;          // data ignored during reset
        @(posedge clk); rst <= 1'b1; data <= 1'b0;

        // Hold in S0, then walk S0->S1->S2->S3->S4 with holds in between
        drive(0); drive(1); drive(0); drive(1); drive(0); drive(0);
        drive(1); drive(0); drive(1); drive(0);       // now in S4
        drive(1);                                      // S4 -1-> S1
        drive(1); drive(1); drive(1);                  // -> S4
        drive(0);                                      // S4 -0-> S0
        drive(1); drive(1); drive(1); drive(1);        // -> S4
        drive(1); drive(1); drive(1); drive(1);        // S4->S1->S2->S3->S4
        drive(1); drive(1); drive(1); drive(1);        // again
        drive(0); drive(0);

        // Asynchronous reset asserted mid-cycle while in S4 (flag=1),
        // released mid-cycle
        drive(1); drive(1); drive(1); drive(1); drive(1);   // reach S4 then keep data=1
        @(posedge clk); data <= 1'b1;
        #2 rst <= 1'b0;                 // between posedge and negedge
        @(negedge clk); #3 rst <= 1'b1; // between negedge and posedge
        drive(1); drive(1); drive(1); drive(1); drive(0); drive(0);

        // Reset pulse that does not cover any clock edge (state S3 -> S0)
        @(posedge clk); data <= 1'b0;
        #1 rst <= 1'b0;
        #2 rst <= 1'b1;
        drive(1); drive(1); drive(1); drive(1); drive(1); drive(0);

        // Reset asserted after negedge, held across a posedge with data=1
        drive(1); drive(1); drive(1);
        @(negedge clk); #2 rst <= 1'b0;
        @(posedge clk); data <= 1'b1;
        @(posedge clk); rst <= 1'b1;
        drive(1); drive(1); drive(1); drive(1); drive(0);

        // Synchronous-style reset (at posedge) while in S4
        @(posedge clk); rst <= 1'b0; data <= 1'b1;
        @(posedge clk); rst <= 1'b1;
        drive(1); drive(1); drive(1); drive(0);

        // Long random section: data biased to 1 so S4 is reached often,
        // with occasional asynchronous reset pulses at off-edge times
        repeat (1500) begin
            @(posedge clk);
            data <= ($urandom % 100) < 65;
            if (($urandom % 60) == 0) begin
                // assert 1-2 units after the posedge, release 1-3 units after
                // a later clock edge (or before the next edge): never at an edge
                #($urandom_range(1, 2)) rst <= 1'b0;
                k = $urandom_range(0, 3);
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
        int errors_flag;
        int errortime_flag;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    logic flag_ref, flag_dut;

    stimulus_gen stim1 (.clk, .rst, .data);
    RefModule good1       (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { flag_ref } === ( { flag_ref } ^ { flag_dut } ^ { flag_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
            if (stats1.errors_flag == 0) stats1.errortime_flag = $time;
            stats1.errors_flag++;
        end
        #1;
    end

    final begin
        if (stats1.errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", stats1.errors_flag, stats1.errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
