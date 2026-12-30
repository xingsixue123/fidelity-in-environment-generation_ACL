`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,valid_a,ready_b;reg[7:0]data_in;wire ready_a,valid_b,rready_a,rvalid_b;wire[9:0]data_out,rdata_out;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(rready_a),.valid_b(rvalid_b),.data_out(rdata_out));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;end endtask
  initial begin rst_n=0;valid_a=0;ready_b=0;data_in=0;#1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;tick;rst_n=1;
    valid_a=1;ready_b=1;for(i=1;i<=12;i=i+1)begin data_in=i*30;tick;end
    ready_b=0;for(i=0;i<10;i=i+1)begin data_in=$urandom;tick;end ready_b=1;tick;
    for(i=0;i<500;i=i+1)begin data_in=$urandom;valid_a=$urandom;ready_b=$urandom;if(i%113==0)rst_n=0;else if(i%113==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
