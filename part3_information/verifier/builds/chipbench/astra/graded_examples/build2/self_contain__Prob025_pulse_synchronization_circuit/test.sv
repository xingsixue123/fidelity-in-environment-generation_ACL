`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk_fast;
reg clk_slow;
reg rst_n;
reg data_in;
wire data_out_ref, data_out_dut;
RefModule oracle(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule dut(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
wire [0:0] expected = {data_out_ref};
wire [0:0] actual = {data_out_dut};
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
task step; begin #2; check(); end endtask
task reset_dut;
    begin
      rst_n=0; #1; check();
      rst_n=1; #1; check(); step(); rst_n=0; #1; check();
      step(); step(); checking=1; check();
      rst_n=1; #1; check();
    end
endtask
integer ticks=0;
task advance;
begin #1;ticks=ticks+1;clk_fast=(ticks%4>=2);clk_slow=((ticks+13)%40>=20);#1;check();end
endtask
initial begin
clk_fast='0; clk_slow='0; rst_n='0; data_in='0;
rst_n=1; #1; reset_dut();

for(i=0;i<6500;i=i+1)begin
// Isolated pulses at varying phase, plus held levels to verify one toggle per high sample.
data_in=((i%257)>=20 && (i%257)<24) || ((i%691)>=51 && (i%691)<63);
advance();
if(i==3071)begin rst_n=0;#1;check();repeat(7)advance();rst_n=1;#1;check();end
end
data_in=0;repeat(100)advance();data_in=1;repeat(4)advance();data_in=0;n=0;
while(!data_out_ref && n<90)begin advance();n=n+1;end
rst_n=0;#1;check();repeat(45)advance();rst_n=1;repeat(80)advance();
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
