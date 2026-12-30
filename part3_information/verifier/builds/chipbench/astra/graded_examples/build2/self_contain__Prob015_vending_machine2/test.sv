`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst;
reg d1;
reg d2;
reg sel;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
RefModule oracle(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
TopModule dut(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
wire [2:0] expected = {out1_ref, out2_ref, out3_ref};
wire [2:0] actual = {out1_dut, out2_dut, out3_dut};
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
clk='0; rst='0; d1='0; d2='0; sel='0;
rst=1; #1; reset_dut();

d1=1;d2=0;sel=0;repeat(3)step();reset_dut();
for(k=0;k<2;k=k+1)begin sel=k;d1=1;d2=0;repeat(20)step();d1=0;d2=1;repeat(20)step();end
for(i=0;i<900;i=i+1) begin d1=rnd();d2=rnd();sel=rnd(); if(i==173 || i==417) reset_dut(); step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
