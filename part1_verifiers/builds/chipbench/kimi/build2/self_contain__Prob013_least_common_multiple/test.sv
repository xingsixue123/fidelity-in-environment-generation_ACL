`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;logic [7:0] A,B;logic vld_in;wire [15:0] lcm_out,rlcm_out;wire [7:0] mcd_out,rmcd_out;wire vld_out,rvld_out;integer errors=0,samples=0,i;
    RefModule refm(.*,.lcm_out(rlcm_out),.mcd_out(rmcd_out),.vld_out(rvld_out));TopModule dut(.*);
    task send(input [7:0] x,input [7:0] y);begin @(negedge clk);A=x;B=y;vld_in=1;@(negedge clk);vld_in=0;while(!rvld_out)@(negedge clk);repeat(2)@(negedge clk);end endtask
    initial begin rst_n=0;A=0;B=0;vld_in=0;#2;@(negedge clk);rst_n=1;
        send(12,18);send(7,13);send(255,255);send(0,9);send(9,0);send(0,0);send(240,180);
        for(i=0;i<20;i=i+1)send($urandom,$urandom);#1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
