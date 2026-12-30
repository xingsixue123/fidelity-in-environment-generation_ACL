`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [7:0]  A;
    wire [15:0] B_ref, B_dut;

    RefModule ref_i (.A(A), .B(B_ref));
    TopModule dut_i (.A(A), .B(B_dut));

    integer errors = 0, samples = 0, err_B = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(B_ref, B_dut, 16)) begin e = 1'b1; err_B++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    integer i;
    initial begin
        A = 8'd0;
        @(posedge clk); #1;
        // exhaustive ascending
        for (i = 0; i < 256; i = i + 1) begin
            A = i[7:0];
            @(posedge clk); #1;
        end
        // exhaustive descending (so every input is also reached from a different previous value)
        for (i = 255; i >= 0; i = i - 1) begin
            A = i[7:0];
            @(posedge clk); #1;
        end
        // random order
        repeat (300) begin
            A = $urandom;
            @(posedge clk); #1;
        end
        $finish;
    end

    final begin
        if (err_B) $display("Hint: Output 'B' has %0d mismatching samples.", err_B);
        else       $display("Hint: Output 'B' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
