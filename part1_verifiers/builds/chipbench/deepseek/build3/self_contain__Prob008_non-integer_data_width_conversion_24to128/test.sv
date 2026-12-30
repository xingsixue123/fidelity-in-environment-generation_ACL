`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,valid_in; reg [23:0] data_in; wire vo1,vo2; wire [127:0] do1,do2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(vo1),.data_out(do1));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(vo2),.data_out(do2));
    always @(posedge clk) begin #1; samples=samples+1; if({vo1,do1}!=={vo2,do2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t valid=%b data=%h ref=%b%h dut=%b%h",$time,valid_in,data_in,vo1,do1,vo2,do2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({vo1,do1}!=={vo2,do2}) errors=errors+1; end
    initial begin
        rst_n=0; valid_in=0; data_in=0; repeat(3) @(negedge clk); rst_n=1;
        for(i=0;i<40;i=i+1) begin @(negedge clk); valid_in=1; data_in=24'h100000+i*24'h010203; end
        for(i=0;i<250;i=i+1) begin @(negedge clk); valid_in=$urandom; data_in=$urandom; end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #40000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
