`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,signed_div_i,start_i,annul_i; reg [31:0] opdata1_i,opdata2_i;
  wire [63:0] result_o,rresult_o; wire ready_o,rready_o; integer errors=0,samples=0,i,k,guard;
  RefModule refdut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(rresult_o),.ready_o(rready_o)); TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({result_o,ready_o} !== {rresult_o,rready_o})errors=errors+1;end endtask
  task divide(input [31:0] aa,input [31:0] bb,input sg);begin
    @(negedge clk);opdata1_i=aa;opdata2_i=bb;signed_div_i=sg;start_i=1;annul_i=0;tick;guard=0;
    while(!rready_o && guard<40)begin tick;guard=guard+1;end
    tick;@(negedge clk);start_i=0;tick;tick;
  end endtask
  initial begin
    rst=1;signed_div_i=0;start_i=0;annul_i=0;opdata1_i=0;opdata2_i=0;tick;tick;rst=0;tick;
    divide(32'd100,32'd7,0);divide(-32'sd100,32'd7,1);divide(32'd100,-32'sd7,1);divide(-32'sd100,-32'sd7,1);
    divide(32'h80000000,32'hffffffff,1);divide(32'hffffffff,32'd3,0);divide(32'd123,32'd0,0);divide(-32'sd123,32'd0,1);
    for(i=0;i<8;i=i+1)divide($urandom,$urandom|1,i[0]);
    @(negedge clk);opdata1_i=32'hdeadbeef;opdata2_i=32'h123;signed_div_i=0;start_i=1;tick;for(k=0;k<10;k=k+1)tick;annul_i=1;tick;annul_i=0;start_i=0;tick;
    @(negedge clk);opdata1_i=1000;opdata2_i=33;start_i=1;tick;for(k=0;k<32;k=k+1)tick;start_i=0;tick;tick;
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
