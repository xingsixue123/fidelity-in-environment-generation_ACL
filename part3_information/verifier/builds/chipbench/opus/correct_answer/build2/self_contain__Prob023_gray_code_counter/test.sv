`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Asynchronous active-low reset: asserted at off-edge times (both counter phases), plus a
// short pulse covering no clock edge. After every release gray_out must become 0001 at the
// 2nd rising edge, then advance every 2 edges through all 16 Gray codes (several wraps).
// gray_out is compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire [3:0] gray_ref, gray_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .gray_out(gray_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_g = 0, errt_g = 0;

    task automatic check();
        samples++;
        if (gray_ref !== gray_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_g == 0) errt_g = $time;
            err_g++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    initial begin
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                        // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        repeat (32*3 + 5) @(negedge clk);       // three full wraps of the 16-value sequence

        // asynchronous resets between edges, at both phases of the divide-by-2
        for (int k = 0; k < 8; k++) begin
            repeat (9 + 3*k) @(negedge clk);
            @(posedge clk); #2 rst_n = 1'b0;
            repeat (1 + k % 2) @(negedge clk);
            if (k % 3 == 0) begin @(posedge clk); #3 rst_n = 1'b1; end   // release in the high phase
            else rst_n = 1'b1;                                            // release at a negedge
        end
        repeat (40) @(negedge clk);

        // short reset pulses that cover no clock edge (both phases)
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        repeat (23) @(negedge clk);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        repeat (36) @(negedge clk);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        repeat (37) @(negedge clk);

        // long reset, then another full wrap
        @(negedge clk); #2 rst_n = 1'b0;
        repeat (5) @(negedge clk);
        rst_n = 1'b1;
        repeat (32 + 7) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_g) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "gray_out", err_g, errt_g);
        else $display("Hint: Output '%s' has no mismatches.", "gray_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
