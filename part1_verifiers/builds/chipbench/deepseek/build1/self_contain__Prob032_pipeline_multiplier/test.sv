`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [3:0] mul_a,mul_b; wire [7:0] mul_r,mul_d;
    wire [7:0] all_r=mul_r, all_d=mul_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b a=%h b=%h ref=%h dut=%h",$time,rst_n,mul_a,mul_b,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;mul_a=0;mul_b=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(20) begin @(negedge clk); mul_a=$urandom;mul_b=$urandom; end
        // alternating edge values
        @(negedge clk); mul_a=4'hF;mul_b=4'hF;
        @(negedge clk); mul_a=4'h0;mul_b=4'hF;
        @(negedge clk); mul_a=4'h8;mul_b=4'h8;
        repeat(6) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<500;i=i+1) begin @(negedge clk); mul_a=$urandom;mul_b=$urandom; if(i%100==0) rst_n=($urandom%7==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
