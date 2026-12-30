`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;logic [7:0] data_in;logic valid_a,ready_b;wire ready_a,valid_b,rready_a,rvalid_b;wire [9:0] data_out,rdata_out;integer errors=0,samples=0,i;
    RefModule refm(.*,.ready_a(rready_a),.valid_b(rvalid_b),.data_out(rdata_out));TopModule dut(.*);
    initial begin rst_n=0;data_in=0;valid_a=0;ready_b=0;#2;@(negedge clk);rst_n=1;
        repeat(60)begin @(negedge clk);valid_a=1;data_in=$urandom;ready_b=1;end
        repeat(1000)begin @(negedge clk);valid_a=$urandom;data_in=$urandom;ready_b=$urandom_range(0,3)!=0;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
