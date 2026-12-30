`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst_n;
    wire data_ref, data_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data_dut));

    integer errors = 0, samples = 0, err_data = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(data_ref, data_dut, 1)) begin e = 1'b1; err_data++; end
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
        cyc(60);
        // reset between edges at every phase of the 6-cycle sequence
        for (n = 0; n < 12; n = n + 1) begin
            cyc(n + 1);
            rst_pulse(2.0 + (n % 7), 1.0 + (n % 3));
            cyc(14);
        end
        // reset held across clock edges
        cyc(7); rst_n = 1'b0; cyc(1); rst_n = 1'b1; cyc(25);
        cyc(3); rst_n = 1'b0; cyc(4); rst_n = 1'b1; cyc(25);
        // reset released in the second half of a cycle
        cyc(5); #2 rst_n = 1'b0; #3 ; @(posedge clk); #7 rst_n = 1'b1; cyc(30);
        // random
        for (n = 0; n < 300; n = n + 1) begin
            cyc($urandom_range(1, 20));
            k = $urandom_range(0, 3);
            if (k == 0)      rst_pulse(1.5 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 4));
            else if (k == 1) rst_pulse(1.0, 8.0 + $urandom_range(0, 14));
            else if (k == 2) begin rst_n = 1'b0; cyc(1 + $urandom_range(0, 2)); rst_n = 1'b1; end
        end
        cyc(40);
        $finish;
    end

    final begin
        if (err_data) $display("Hint: Output 'data' has %0d mismatching samples.", err_data);
        else          $display("Hint: Output 'data' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
