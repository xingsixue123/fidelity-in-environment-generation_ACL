`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,valid_a,data_a;wire ready_a,valid_b,rready_a,rvalid_b;wire[5:0]data_b,rdata_b;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(rready_a),.valid_b(rvalid_b),.data_b(rdata_b));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;end endtask
  initial begin rst_n=0;valid_a=0;data_a=0;#1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;tick;rst_n=1;
    valid_a=1;for(i=0;i<18;i=i+1)begin data_a=i[0]^i[1];tick;end
    for(i=0;i<500;i=i+1)begin valid_a=$urandom;data_a=$urandom;if(i%71==0)rst_n=0;else if(i%71==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
