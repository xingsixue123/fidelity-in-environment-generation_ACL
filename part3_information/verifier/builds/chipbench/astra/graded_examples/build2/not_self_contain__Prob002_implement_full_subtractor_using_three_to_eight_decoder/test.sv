`timescale 1ns/1ps
module tb;
reg completed=0;
reg A;
reg B;
reg Ci;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule oracle(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
TopModule dut(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
wire [1:0] expected = {D_ref, Co_ref};
wire [1:0] actual = {D_dut, Co_dut};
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

initial begin
A='0; B='0; Ci='0;
#1; checking=1;

for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
