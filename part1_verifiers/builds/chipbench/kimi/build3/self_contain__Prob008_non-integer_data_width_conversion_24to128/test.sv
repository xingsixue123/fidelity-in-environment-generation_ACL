`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,valid_in;logic[23:0]data_in;wire valid_out,rvalid_out;wire[127:0]data_out,rdata_out;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,valid_in,data_in,valid_out,data_out);TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(rvalid_out),.data_out(rdata_out));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;end
  initial begin rst_n=0;valid_in=0;data_in=0;@(negedge clk);rst_n=1;valid_in=1;
    for(k=0;k<400;k=k+1)begin data_in=k*24'h12345+24'habcdef;valid_in=$urandom_range(0,4)!=0;if(k%157==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
