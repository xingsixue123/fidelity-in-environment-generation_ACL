`timescale 1 ps/1 ps
`default_nettype wire

// clk_in: #5 half period -> rising edges at 5,15,25,..., falling edges at 10,20,...
// Samples are taken 1 time unit before EVERY edge of clk_in (t = 4, 9, 14, ...), so both the
// posedge-clocked and the negedge-clocked half of the divider are observed.
// rst (active low) is only changed 1..3 units after an edge (never on an edge or a sample instant)
// and is always held over at least one rising and one falling edge.
module tb_stim (
    input            clk_in,
    output logic     rst
);
    task automatic wait_safe();
        while (($time % 5) < 1 || ($time % 5) > 3) #1;
    endtask

    // assert reset after `pre` time units, hold for at least one rising and one falling edge plus `extra`
    task automatic rst_pulse(input int pre, input int extra);
        #(pre); wait_safe(); rst = 1'b0;
        @(posedge clk_in); @(negedge clk_in);
        #(extra); wait_safe(); rst = 1'b1;
    endtask

    int i, k, ph;
    initial begin
        rst = 1'b1;                  // output undefined before the first reset
        #2  rst = 1'b0;
        #31 rst = 1'b1;              // released at t=33 (clk_in high)
        repeat (7 * 40) @(posedge clk_in);   // 40 output periods

        // reset asserted at every counter value and at both clock phases, released at both phases
        for (k = 0; k < 7; k++)
            for (ph = 0; ph < 4; ph++) begin
                repeat (7 * 3 + k) @(posedge clk_in);
                rst_pulse((ph[0] ? 6 : 2), (ph[1] ? 5 : 0) + 10 * (k % 3));
            end
        repeat (7 * 10) @(posedge clk_in);

        // long reset
        rst_pulse(1, 200);
        repeat (7 * 20) @(posedge clk_in);

        // random resets
        for (i = 0; i < 40; i++) begin
            repeat ($urandom_range(1, 60)) @(posedge clk_in);
            rst_pulse($urandom_range(1, 8), $urandom_range(0, 40));
        end
        repeat (7 * 60) @(posedge clk_in);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_clk_out7 = 0, errortime_clk_out7 = 0, samples = 0;

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    logic clk_out7_ref, clk_out7_dut;

    tb_stim stim1 (.clk_in(clk_in), .rst(rst));

    RefModule good1 (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
    TopModule top_module1 (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));

    // race-free sampling: 1 time unit before every edge of clk_in (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (clk_out7_ref !== (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref)) begin
                if (errors_clk_out7 == 0) errortime_clk_out7 = $time;
                errors_clk_out7++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", errors_clk_out7, errortime_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
