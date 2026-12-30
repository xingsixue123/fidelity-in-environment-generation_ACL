`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst=1,signed_div_i=0,start_i=0,annul_i=0;reg[31:0]opdata1_i=0,opdata2_i=1;wire[63:0]result_o,rresult_o;wire ready_o,rready_o;
 integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(rresult_o),.ready_o(rready_o));TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o),.ready_o(ready_o));
 always @(negedge clk)begin samples=samples+1;if({result_o,ready_o}!=={rresult_o,rready_o})errors=errors+1;end
 task run(input[31:0]x,input[31:0]y,input s);begin
  @(posedge clk);opdata1_i<=x;opdata2_i<=y;signed_div_i<=s;start_i<=1;annul_i<=0;
  wait(rready_o===1);@(negedge clk);@(posedge clk);start_i<=0;@(posedge clk);
 end endtask
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst<=0;
  run(100,7,0);run(32'hfffffff9,7,1);run(32'hfffffff9,32'hfffffffd,1);run(100,32'hfffffffd,1);run(32'h80000000,32'hffffffff,1);run(32'hffffffff,3,0);run(123,0,0);run(32'h80000000,0,1);
  for(i=0;i<25;i=i+1)run($urandom,$urandom|1,i[0]);
  @(posedge clk);opdata1_i<=1000;opdata2_i<=9;start_i<=1;repeat(8)@(posedge clk);annul_i<=1;@(posedge clk);annul_i<=0;start_i<=0;repeat(3)@(posedge clk);
  @(posedge clk);opdata1_i<=1000;opdata2_i<=9;start_i<=1;repeat(10)@(posedge clk);start_i<=0;repeat(4)@(posedge clk);
  @(posedge clk);rst<=1;repeat(2)@(posedge clk);rst<=0;run(81,9,0);
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
