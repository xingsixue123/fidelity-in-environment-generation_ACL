`timescale 1ns/1ps

// Testbench skeleton (shared convention):
//  * clk rising edges at 5, 15, 25 ... ns (period 10).
//  * stimulus is applied 1 ns after a rising edge (blocking assignments in one initial block).
//  * outputs are compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge, i.e. right after the
//    edge (before the stimulus changes), after the stimulus change, after the falling edge and
//    just before the next rising edge.  A reference bit that is X matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    wire [3:0] Q_ref, Q_dut;

    RefModule  ref_i (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
    TopModule  dut_i (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

    integer errors = 0, samples = 0, err_Q = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(Q_ref, Q_dut, 4)) begin e = 1'b1; err_Q++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    // ---------------- stimulus ----------------
    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    initial begin
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                // asynchronous assertion before the first clock edge
        cyc(3);
        rst_n = 1'b1;                   // release just after a rising edge
        cyc(40);
        // reset asserted mid-cycle (between edges) in the middle of a run
        #3 rst_n = 1'b0;
        cyc(2);
        #2 rst_n = 1'b1;
        cyc(30);
        // very short reset pulse between two edges
        #2 rst_n = 1'b0;
        #1 rst_n = 1'b1;
        cyc(25);
        // reset pulse covering a clock edge
        rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1;
        cyc(20);
        $finish;
    end

    final begin
        if (err_Q) $display("Hint: Output 'Q' has %0d mismatching samples.", err_Q);
        else       $display("Hint: Output 'Q' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
