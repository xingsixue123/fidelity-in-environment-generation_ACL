`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst_n;
reg a;
wire match_ref, match_dut;
RefModule oracle(.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));
wire [0:0] expected = {match_ref};
wire [0:0] actual = {match_dut};
wire legacy_match;
RefModule #(.REF_LEGACY_MATCH_RESET(1)) compat(.clk(clk),.rst_n(rst_n),.a(a),.match(legacy_match));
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

        bad=bad && (match_dut !== legacy_match);
        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step; reg saved_a;
    begin
      #2;check();clk=1;#2;check();saved_a=a;a=~a;#1;check();clk=0;#2;check();a=saved_a;#1;check();
    end
endtask
task reset_dut;
    begin
      rst_n=0; #1; check();
      rst_n=1; #1; check(); step(); rst_n=0; #1; check();
      step(); step(); checking=1; check();
      rst_n=1; #1; check();
    end
endtask

initial begin
clk='0; rst_n='0; a='0;
rst_n=1; #1; reset_dut();

for(j=7;j>=0;j=j-1)begin a=(8'h71>>j)&1;step();end a=0;step();reset_dut();
for(i=0;i<256;i=i+1) for(j=7;j>=0;j=j-1) begin a=(i>>j)&1;step();end
for(i=0;i<1000;i=i+1) begin a=rnd(); if(i==173 || i==417) reset_dut(); step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
