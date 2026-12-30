`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,valid_in;reg[23:0]data_in;wire valid_out,rvalid_out;wire[127:0]data_out,rdata_out;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(rvalid_out),.data_out(rdata_out));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;end endtask
  initial begin rst_n=0;valid_in=0;data_in=0;#1;samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;tick;rst_n=1;
    valid_in=1;for(i=0;i<48;i=i+1)begin data_in={i[7:0],8'h5a,~i[7:0]};tick;if(i%7==6)begin valid_in=0;tick;valid_in=1;end end
    for(i=0;i<500;i=i+1)begin valid_in=$urandom;data_in=$urandom;if(i%109==0)rst_n=0;else if(i%109==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
