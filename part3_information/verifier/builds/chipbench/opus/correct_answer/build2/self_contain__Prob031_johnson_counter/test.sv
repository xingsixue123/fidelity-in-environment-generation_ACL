`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire [3:0] Q_ref, Q_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_Q = 0, errt_Q = 0;

    task automatic check();
        samples++;
        if (Q_ref !== Q_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_Q == 0) errt_Q = $time;
            err_Q++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    initial begin
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        repeat (37) @(negedge clk);            // several full 8-state cycles
        // asynchronous reset asserted between clock edges (shortly after a posedge)
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        repeat (13) @(negedge clk);
        // short reset pulse that does not overlap any clock edge
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        repeat (20) @(negedge clk);
        // reset released at a negedge in the middle of the cycle
        @(posedge clk); #3 rst_n = 1'b0;
        @(negedge clk); @(negedge clk); rst_n = 1'b1;
        repeat (25) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", err_Q, errt_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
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
