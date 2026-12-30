`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg [3:0] mul_a;
    reg [3:0] mul_b;
    wire [7:0] mul_out;
    wire [7:0] mul_out_ref;
    wire [7:0] mul_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({mul_out_ref} !== {mul_out_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;mul_a=0;mul_b=0;check;tick;rst_n=1;
for(i=0;i<16;i=i+1)begin mul_a=i;mul_b=15-i;tick;end
repeat(500)begin @(negedge clk);mul_a=$urandom;mul_b=$urandom;if($urandom%200==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
