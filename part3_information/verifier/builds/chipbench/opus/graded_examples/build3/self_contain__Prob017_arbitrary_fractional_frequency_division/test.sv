`timescale 1 ps/1 ps
`default_nettype wire

// clk_in: #5 half period -> rising edges at 5,15,25,..., falling edges at 10,20,...
// Samples are taken 1 time unit before every edge of clk_in (t = 4, 9, 14, ...).
// rst (active low, "clk_out is 0 while rst is low") is changed only 1..3 units after an edge,
// so a sample always falls between a reset change and the next clock edge.
module tb_stim (
    input            clk_in,
    output logic     rst
);
    task automatic wait_safe();
        while (($time % 5) < 1 || ($time % 5) > 3) #1;
    endtask

    task automatic rst_pulse(input int pre, input int len);
        #(pre); wait_safe(); rst = 1'b0;
        #(len); wait_safe(); rst = 1'b1;
    endtask

    int i, k;
    initial begin
        rst = 1'b1;                  // output undefined before the first reset
        #2  rst = 1'b0;
        #31 rst = 1'b1;              // released at t=33 while clk_in is high
        repeat (87 * 12) @(posedge clk_in);  // 12 full 87-cycle frames (120 output periods)

        // reset asserted at many points of the frame (8-cycle and 9-cycle periods, high and low
        // phase, around the parity flips at cyc_cnt 23 and 86), short (no edge) and long pulses
        for (k = 0; k < 87; k += 2) begin
            repeat (87 + k) @(posedge clk_in);
            rst_pulse(1 + (k % 3) * 5, (k % 4 == 0) ? 2 : 5 + 10 * (k % 7));
        end
        for (k = 1; k < 87; k += 6) begin
            repeat (k) @(posedge clk_in);
            rst_pulse(2, 1);         // very short pulse between two edges
        end
        repeat (87 * 3) @(posedge clk_in);
        rst_pulse(7, 300);           // long reset
        repeat (87 * 4) @(posedge clk_in);

        // random resets
        for (i = 0; i < 40; i++) begin
            repeat ($urandom_range(1, 200)) @(posedge clk_in);
            rst_pulse($urandom_range(1, 8), $urandom_range(1, 60));
        end
        repeat (87 * 10) @(posedge clk_in);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_clk_out = 0, errortime_clk_out = 0, samples = 0;

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    logic clk_out_ref, clk_out_dut;

    tb_stim stim1 (.clk_in(clk_in), .rst(rst));

    RefModule good1 (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
    TopModule top_module1 (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));

    // race-free sampling: 1 time unit before every edge of clk_in (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (clk_out_ref !== (clk_out_ref ^ clk_out_dut ^ clk_out_ref)) begin
                if (errors_clk_out == 0) errortime_clk_out = $time;
                errors_clk_out++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_clk_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", errors_clk_out, errortime_clk_out);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #3000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
