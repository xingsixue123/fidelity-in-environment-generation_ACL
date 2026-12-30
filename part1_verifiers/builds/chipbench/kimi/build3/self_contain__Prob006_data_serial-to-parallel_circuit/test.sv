`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,valid_a,data_a;wire ready_a,valid_b,rready_a,rvalid_b;wire[5:0]data_b,rdata_b;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,valid_a,data_a,ready_a,valid_b,data_b);
  TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(rready_a),.valid_b(rvalid_b),.data_b(rdata_b));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;end
  initial begin rst_n=0;valid_a=0;data_a=0;@(negedge clk);rst_n=1;valid_a=1;
    for(k=0;k<1000;k=k+1)begin data_a=(k%6==0)?1:$urandom;valid_a=$urandom_range(0,4)!=0;if(k%127==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
