`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n;
    reg [3:0] mul_a, mul_b;
    wire [7:0] out_r, out_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(out_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(out_d));
    task check; begin
        samples=samples+1;
        if(out_d!==out_r) begin
            if(errors<5) $display("MISMATCH at %0t: ref=%h dut=%h",$time,out_r,out_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; mul_a=0; mul_b=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<500;i=i+1) begin @(negedge clk); mul_a=$urandom; mul_b=$urandom; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
