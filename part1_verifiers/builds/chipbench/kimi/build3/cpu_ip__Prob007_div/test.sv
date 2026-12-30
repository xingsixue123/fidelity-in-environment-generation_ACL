`timescale 1ps/1ps
module tb;
  logic clk=0,rst,signed_div_i,start_i,annul_i;logic[31:0]opdata1_i,opdata2_i;
  wire[63:0]result_o,rresult_o;wire ready_o,rready_o;integer errors=0,samples=0,k,j;
  always #5 clk=~clk;
  RefModule refm(clk,rst,signed_div_i,opdata1_i,opdata2_i,start_i,annul_i,result_o,ready_o);
  TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(rresult_o),.ready_o(rready_o));
  always@(posedge clk)begin#1;samples=samples+1;if({result_o,ready_o}!=={rresult_o,rready_o})errors=errors+1;end
  task idle_edge;begin@(negedge clk);start_i=0;annul_i=0;end endtask
  task run_div(input logic[31:0]a,b,input logic s);begin
    @(negedge clk);opdata1_i=a;opdata2_i=b;signed_div_i=s;start_i=1;annul_i=0;
    if(b==0)repeat(2)@(negedge clk);else begin
      repeat(32)@(negedge clk);opdata1_i=$urandom;opdata2_i=$urandom;signed_div_i=$urandom;
      repeat(2)@(negedge clk);
    end
    start_i=0;@(negedge clk);
  end endtask
  initial begin rst=1;signed_div_i=0;opdata1_i=0;opdata2_i=0;start_i=0;annul_i=0;
    repeat(2)@(negedge clk);rst=0;
    run_div(100,7,0);run_div(-100,7,1);run_div(100,-7,1);run_div(-100,-7,1);
    run_div(32'h80000000,32'hffffffff,1);run_div(32'hffffffff,0,0);
    for(k=0;k<15;k=k+1)run_div($urandom,$urandom,$urandom);
    @(negedge clk);opdata1_i=99;opdata2_i=5;start_i=1;repeat(10)@(negedge clk);annul_i=1;@(negedge clk);annul_i=0;start_i=0;
    repeat(3)@(negedge clk);opdata1_i=88;opdata2_i=9;start_i=1;repeat(20)@(negedge clk);start_i=0;repeat(16)@(negedge clk);
    @(negedge clk);$finish;end
  initial begin#200000;$display("TIMEOUT");$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
