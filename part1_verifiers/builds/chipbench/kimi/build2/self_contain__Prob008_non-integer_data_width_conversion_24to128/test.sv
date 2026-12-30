`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,valid_in;logic [23:0] data_in;wire valid_out,rvalid_out;wire [127:0] data_out,rdata_out;integer errors=0,samples=0,i;
    RefModule refm(.*,.valid_out(rvalid_out),.data_out(rdata_out));TopModule dut(.*);
    initial begin rst_n=0;valid_in=0;data_in=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<40;i=i+1)begin @(negedge clk);valid_in=1;data_in={8'(i+1),8'(i+2),8'(i+3)};end
        repeat(800)begin @(negedge clk);valid_in=$urandom_range(0,3)!=0;data_in=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
