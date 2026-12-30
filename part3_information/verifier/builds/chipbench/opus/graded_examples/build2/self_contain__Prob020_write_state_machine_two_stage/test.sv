`timescale 1 ps/1 ps

// Two-process Moore FSM (S0..S4, flag=1 in S4). Clock period 10 (posedges at
// 5,15,...); data changes right after posedges; flag is compared twice per cycle
// (3 time units after each clock edge), so designs clocked on the wrong edge or
// with a registered (delayed) flag fail.
// rst is asynchronous active low (clarification): resets asserted mid-cycle are
// checked before the next clock edge (flag must be 0 at once), and short rst
// pulses without a clock edge must return the FSM to S0.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    wire  flag_ref, flag_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    task automatic sample;
        samples++;
        if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask
    always @(posedge clk) #3 sample();
    always @(negedge clk) #3 sample();

    task automatic bitin(input logic v);
        @(posedge clk) data <= v;
    endtask

    task automatic reset_after_pos(input int cycles);
        @(posedge clk); #1 rst = 0;
        repeat (cycles) @(posedge clk);
        #1 rst = 1;
    endtask
    task automatic pulse_after_neg();
        @(negedge clk); #1 rst = 0; #1 rst = 1;
    endtask

    initial begin
        rst = 0; data = 0;
        repeat (3) @(posedge clk);
        #1 rst = 1;
        // walk through the table: zeros hold, ones advance, S4 -> S1/S0
        bitin(0); bitin(1); bitin(0); bitin(1); bitin(0); bitin(0); bitin(1); bitin(0); bitin(1);
        bitin(0); bitin(0);                         // stay in S4? no: S4 -> S0 on 0
        repeat (4) bitin(1); bitin(1);              // S4 -> S1 on 1
        repeat (3) bitin(1); bitin(0); bitin(0);
        repeat (8) bitin(1);
        repeat (3) bitin(0);
        // reset while in S4 (flag must drop immediately) and in other states
        repeat (4) bitin(1);
        reset_after_pos(2);
        repeat (3) bitin(1); bitin(0);
        reset_after_pos(1);
        repeat (4) bitin(1); bitin(0);
        // short pulses: in S4, and in S3 (next '1' must not reach S4)
        repeat (4) bitin(1); pulse_after_neg(); bitin(0); bitin(0);
        repeat (3) bitin(1); pulse_after_neg(); bitin(1); bitin(0); bitin(0);
        // random
        for (int n = 0; n < 3000; n++) begin
            int r;
            r = $urandom_range(0, 199);
            if (r == 0) reset_after_pos($urandom_range(1, 2));
            else if (r == 1) pulse_after_neg();
            else bitin($urandom_range(0, 2) != 0);
        end
        bitin(0);
        @(negedge clk);
        #4 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
