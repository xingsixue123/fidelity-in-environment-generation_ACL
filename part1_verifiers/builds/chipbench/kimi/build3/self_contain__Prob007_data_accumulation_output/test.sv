`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,valid_a,ready_b;logic[7:0]data_in;wire ready_a,valid_b,rready_a,rvalid_b;wire[9:0]data_out,rdata_out;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,data_in,valid_a,ready_b,ready_a,valid_b,data_out);
  TopModule dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(rready_a),.valid_b(rvalid_b),.data_out(rdata_out));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;end
  initial begin rst_n=0;valid_a=0;ready_b=0;data_in=0;@(negedge clk);rst_n=1;
    for(k=0;k<1200;k=k+1)begin valid_a=$urandom_range(0,4)!=0;ready_b=$urandom_range(0,3)!=0;data_in=$urandom;if(k%191==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
