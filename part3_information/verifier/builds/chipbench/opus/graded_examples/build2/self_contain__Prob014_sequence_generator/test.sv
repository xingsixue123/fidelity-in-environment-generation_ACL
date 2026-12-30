`timescale 1 ps/1 ps

// Cyclic 001011 generator. Clock period 10 (posedges at 5,15,...); data is
// compared twice per cycle (3 time units after each clock edge).
// After reset release the sequence is 0,0,1,0,1,1,0,0,1,... (data is the
// registered bit 5 of a rotating 001011 register; data = 0 during reset).
// rst_n is asynchronous (prompt): resets are asserted mid-cycle and checked
// before the next clock edge, and short rst_n pulses without any clock edge
// must restart the sequence.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire  data_ref, data_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data_dut));

    task automatic sample;
        samples++;
        if (data_ref !== (data_ref ^ data_dut ^ data_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask
    always @(posedge clk) #3 sample();
    always @(negedge clk) #3 sample();

    // reset asserted 1 time unit after a posedge (checked at +3), held for some edges
    task automatic reset_after_pos(input int cycles);
        @(posedge clk); #1 rst_n = 0;
        repeat (cycles) @(posedge clk);
        #1 rst_n = 1;
    endtask
    // reset asserted 1 time unit after a negedge, released mid-cycle after a negedge
    task automatic reset_after_neg(input int cycles);
        @(negedge clk); #1 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #1 rst_n = 1;
    endtask
    // short pulse with no clock edge inside (checked right after it)
    task automatic pulse_after_pos();
        @(posedge clk); #1 rst_n = 0; #1 rst_n = 1;
    endtask
    task automatic pulse_after_neg();
        @(negedge clk); #1 rst_n = 0; #1 rst_n = 1;
    endtask

    initial begin
        rst_n = 0;
        repeat (3) @(posedge clk);
        #1 rst_n = 1;
        repeat (20) @(posedge clk);
        for (int k = 0; k < 6; k++) begin        // reset at every phase of the sequence
            repeat (k + 1) @(posedge clk);
            reset_after_pos(1 + k % 3);
            repeat (9) @(posedge clk);
        end
        for (int k = 0; k < 6; k++) begin
            repeat (k + 2) @(posedge clk);
            reset_after_neg(1 + k % 2);
            repeat (8) @(posedge clk);
        end
        for (int k = 0; k < 6; k++) begin
            repeat (k + 3) @(posedge clk);
            pulse_after_pos();
            repeat (7) @(posedge clk);
            pulse_after_neg();
            repeat (k + 5) @(posedge clk);
        end
        repeat (100) begin
            repeat ($urandom_range(1, 20)) @(posedge clk);
            case ($urandom_range(0, 3))
                0: reset_after_pos($urandom_range(1, 3));
                1: reset_after_neg($urandom_range(1, 3));
                2: pulse_after_pos();
                3: pulse_after_neg();
            endcase
        end
        repeat (30) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "data");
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
