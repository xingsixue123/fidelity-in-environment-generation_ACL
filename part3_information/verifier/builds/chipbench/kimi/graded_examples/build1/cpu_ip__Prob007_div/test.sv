`timescale 1ns/1ps
module tb;
 reg clk=0,rst,signed_div_i,start_i,annul_i;reg [31:0] opdata1_i,opdata2_i;wire [63:0] result_o,expected;wire ready_o,rready_o;
 integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst,signed_div_i,opdata1_i,opdata2_i,start_i,annul_i,expected,rready_o);TopModule dut(clk,rst,signed_div_i,opdata1_i,opdata2_i,start_i,annul_i,result_o,ready_o);
 task check;begin #1;samples=samples+1;if({result_o,ready_o}!=={expected,rready_o})begin if(errors==0)$display("first mismatch time=%0t got=%h/%b expected=%h/%b operands=%h/%h signed=%b count=%0d",$time,result_o,ready_o,expected,rready_o,opdata1_i,opdata2_i,signed_div_i,samples);errors=errors+1;end end endtask
 task run(input s,input [31:0] x,input [31:0] y);begin
  @(negedge clk)signed_div_i=s;opdata1_i=x;opdata2_i=y;start_i=1;annul_i=0;@(posedge clk);check;
  while(!rready_o)begin @(posedge clk);check;end
  repeat(2)begin @(posedge clk);check;end @(negedge clk)start_i=0;@(posedge clk);check;
 end endtask
 initial begin rst=1;signed_div_i=0;start_i=0;annul_i=0;opdata1_i=0;opdata2_i=0;@(posedge clk);check;@(negedge clk)rst=0;
  run(0,100,7);run(1,-100,7);run(1,100,-7);run(1,-100,-7);run(0,32'h7fffffff,3);run(1,32'hc0000000,32'h00000003);run(0,55,0);run(1,-55,0);
  for(i=0;i<8;i=i+1)run($urandom,$urandom&32'h7fffffff,$urandom|1);
  @(negedge clk)signed_div_i=0;opdata1_i=99;opdata2_i=4;start_i=1;@(posedge clk);check;repeat(5)begin @(posedge clk);check;end
  @(negedge clk)annul_i=1;@(posedge clk);check;@(negedge clk)annul_i=0;start_i=0;@(posedge clk);check;
  @(negedge clk)rst=1;@(posedge clk);check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
