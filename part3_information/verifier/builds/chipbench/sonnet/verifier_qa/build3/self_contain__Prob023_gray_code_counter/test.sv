`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    wire [3:0] gray_ref, gray_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .gray_out(gray_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .gray_out(gray_dut));

    integer errors = 0, samples = 0, err_g = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(gray_ref, gray_dut, 4)) begin e = 1'b1; err_g++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // asynchronous reset pulse starting 'off' ns after a rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst_n = 1'b0;
        #(w) rst_n = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, k;
    initial begin
        rst_n = 1'b1;
        #2 rst_n = 1'b0;               // asynchronous assertion before the first clock edge
        cyc(3);
        rst_n = 1'b1;
        cyc(80);                       // 2.5 full wraps of the 16-value sequence
        // reset between edges at every phase (odd and even number of cycles since release)
        for (n = 0; n < 24; n = n + 1) begin
            cyc(n + 1);
            rst_pulse(2.0 + (n % 7), 1.0 + (n % 3));
            cyc(10);
        end
        cyc(33);
        // reset held across edges
        rst_n = 1'b0; cyc(1); rst_n = 1'b1; cyc(7);
        rst_n = 1'b0; cyc(3); rst_n = 1'b1; cyc(40);
        // released in the second half of a cycle
        cyc(5); #2 rst_n = 1'b0; #3 ; @(posedge clk); #7 rst_n = 1'b1; cyc(30);
        cyc(1); #2 rst_n = 1'b0; #3 ; @(posedge clk); #7 rst_n = 1'b1; cyc(30);
        // random
        for (n = 0; n < 300; n = n + 1) begin
            cyc($urandom_range(1, 40));
            k = $urandom_range(0, 3);
            if (k == 0)      rst_pulse(1.5 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 4));
            else if (k == 1) rst_pulse(1.0, 8.0 + $urandom_range(0, 14));
            else if (k == 2) begin rst_n = 1'b0; cyc(1 + $urandom_range(0, 2)); rst_n = 1'b1; end
        end
        cyc(70);
        $finish;
    end

    final begin
        if (err_g) $display("Hint: Output 'gray_out' has %0d mismatching samples.", err_g);
        else       $display("Hint: Output 'gray_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
