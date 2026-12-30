`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst;
reg data;
wire flag_ref, flag_dut;
RefModule oracle(.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
TopModule dut(.clk(clk), .rst(rst), .data(data), .flag(flag_dut));
wire [0:0] expected = {flag_ref};
wire [0:0] actual = {flag_dut};
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;

        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step;
    begin
      #2; check(); clk=1; #2; check(); clk=0; #2; check();
    end
endtask
task reset_dut;
    begin
      rst=0; #1; check();
      rst=1; #1; check(); step(); rst=0; #1; check();
      step(); step(); checking=1; check();
      rst=1; #1; check();
    end
endtask

initial begin
clk='0; rst='0; data='0;
rst=1; #1; reset_dut();

for(j=3;j>=0;j=j-1)begin data=(4'hb>>j)&1;step();end data=0;step();reset_dut();
for(i=0;i<256;i=i+1) for(j=7;j>=0;j=j-1) begin data=(i>>j)&1;step();end
for(i=0;i<600;i=i+1) begin data=rnd(); if(i==173 || i==417) reset_dut(); step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
