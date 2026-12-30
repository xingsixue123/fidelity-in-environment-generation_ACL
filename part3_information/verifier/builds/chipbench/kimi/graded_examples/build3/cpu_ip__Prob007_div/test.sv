`timescale 1ns/1ps
module tb;
reg rst,signed_div_i,start_i,annul_i; reg [31:0] opdata1_i,opdata2_i;
wire [63:0] result_o_ref,result_o_dut;
wire ready_o_ref,ready_o_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.signed_div_i(signed_div_i),.start_i(start_i),.annul_i(annul_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.clk(clk),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule dut(.rst(rst),.signed_div_i(signed_div_i),.start_i(start_i),.annul_i(annul_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.clk(clk),.result_o(result_o_dut),.ready_o(ready_o_dut));
task sample;begin #1;samples=samples+1;if(({ready_o_ref,result_o_ref[31:0]} !== {ready_o_dut,result_o_dut[31:0]}) || ((!signed_div_i || !opdata1_i[31]) && result_o_ref[63:32] !== result_o_dut[63:32])) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst=1;signed_div_i=0;start_i=0;annul_i=0;opdata1_i=0;opdata2_i=0;
  #2 sample;repeat(2) tick;@(negedge clk);rst=0;
  for(i=0;i<10;i=i+1) begin
    opdata1_i=(i==0)?32'hffffff9c:(i==1)?32'h7ffffffe:($urandom&32'h7fffffff);
    opdata2_i=(i==0)?32'hfffffff9:(i==1)?32'h80000001:(i==2)?0:$urandom;
    signed_div_i=(i==0)?1'b1:i[0];start_i=1;annul_i=0;
    if(i==8)opdata2_i=32'hfffffffd;
    tick;@(negedge clk);
    repeat(40) begin tick;@(negedge clk);end
    start_i=0;tick;@(negedge clk);
  end
  opdata1_i=100;opdata2_i=7;start_i=1;tick;@(negedge clk);
  repeat(5) begin tick;@(negedge clk);end annul_i=1;tick;@(negedge clk);annul_i=0;start_i=0;
  repeat(3) begin tick;@(negedge clk);end
  opdata1_i=100;opdata2_i=9;signed_div_i=0;start_i=1;tick;@(negedge clk);
  repeat(20) begin tick;@(negedge clk);end
  start_i=0;repeat(20) begin tick;@(negedge clk);end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
