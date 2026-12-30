`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [3:0] A_in;
    reg  [3:0] B_in;
    reg        C_1;
    wire [3:0] S_ref, S_dut;
    wire       CO_ref, CO_dut;

    RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    integer errors = 0, samples = 0, err_S = 0, err_CO = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(S_ref,  S_dut,  4)) begin e = 1'b1; err_S++;  end
        if (bad_bits(CO_ref, CO_dut, 1)) begin e = 1'b1; err_CO++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    integer i, k;
    initial begin
        A_in = 4'd0; B_in = 4'd0; C_1 = 1'b0;
        @(posedge clk); #1;
        // exhaustive: all 512 input combinations
        for (i = 0; i < 512; i = i + 1) begin
            {C_1, A_in, B_in} = i[8:0];
            @(posedge clk); #1;
        end
        // exhaustive again in a different order (carry-in toggling fastest) to expose any state/ordering effects
        for (i = 0; i < 512; i = i + 1) begin
            k = (i * 37 + 11) % 512;
            {A_in, B_in, C_1} = k[8:0];
            @(posedge clk); #1;
        end
        // random
        repeat (200) begin
            A_in = $urandom; B_in = $urandom; C_1 = $urandom;
            @(posedge clk); #1;
        end
        $finish;
    end

    final begin
        if (err_S)  $display("Hint: Output 'S' has %0d mismatching samples.", err_S);
        else        $display("Hint: Output 'S' has no mismatches.");
        if (err_CO) $display("Hint: Output 'CO' has %0d mismatching samples.", err_CO);
        else        $display("Hint: Output 'CO' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
