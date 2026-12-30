`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;logic [3:0] mul_a,mul_b;wire [7:0] mul_out,rmul_out;integer errors=0,samples=0,i,j;
    RefModule refm(.*,.mul_out(rmul_out));TopModule dut(.*);
    initial begin rst_n=0;mul_a=0;mul_b=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<16;i=i+1)for(j=0;j<16;j=j+1)begin @(negedge clk);mul_a=i;mul_b=j;end
        repeat(300)begin @(negedge clk);mul_a=$urandom;mul_b=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(mul_out!==rmul_out)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(mul_out!==rmul_out)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
