`timescale 1 ps/1 ps

// 4-bit Gray counter advancing every two clock cycles (0000 after reset, 0001
// from the 2nd rising edge after release, then 0011 from the 4th, ...; wraps
// after 1000). Clock period 10 (posedges at 5,15,...); gray_out is compared
// twice per cycle (3 time units after each clock edge).
// rst_n is asynchronous (prompt): resets asserted mid-cycle are checked before
// the next clock edge (gray_out = 0 at once), and short rst_n pulses without a
// clock edge must restart the count.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    wire  [3:0] gray_ref, gray_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_dut));

    task automatic sample;
        samples++;
        if (gray_ref !== (gray_ref ^ gray_dut ^ gray_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask
    always @(posedge clk) #3 sample();
    always @(negedge clk) #3 sample();

    task automatic reset_after_pos(input int cycles);
        @(posedge clk); #1 rst_n = 0;
        repeat (cycles) @(posedge clk);
        #1 rst_n = 1;
    endtask
    task automatic reset_after_neg(input int cycles);
        @(negedge clk); #1 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #1 rst_n = 1;
    endtask
    task automatic pulse_after_neg();
        @(negedge clk); #1 rst_n = 0; #1 rst_n = 1;
    endtask
    task automatic pulse_after_pos();
        @(posedge clk); #1 rst_n = 0; #1 rst_n = 1;
    endtask

    initial begin
        rst_n = 0;
        repeat (3) @(posedge clk);
        #1 rst_n = 1;
        repeat (80) @(posedge clk);          // more than two full cycles of 16 codes
        for (int k = 0; k < 8; k++) begin
            repeat (k + 3) @(posedge clk);
            reset_after_pos(1 + k % 3);
            repeat (k + 5) @(posedge clk);
            reset_after_neg(1 + k % 2);
            repeat (k + 7) @(posedge clk);
            pulse_after_neg();
            repeat (k + 4) @(posedge clk);
            pulse_after_pos();
        end
        repeat (40) begin
            repeat ($urandom_range(1, 40)) @(posedge clk);
            case ($urandom_range(0, 3))
                0: reset_after_pos($urandom_range(1, 3));
                1: reset_after_neg($urandom_range(1, 3));
                2: pulse_after_pos();
                3: pulse_after_neg();
            endcase
        end
        repeat (70) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");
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
