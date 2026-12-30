`timescale 1ns/1ps
module tb;
reg completed=0;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule oracle(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
TopModule dut(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));
wire [7:0] expected = {out_c_ref};
wire [7:0] actual = {out_c_dut};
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
in_A='0; in_B='0; in_operation='0;
#1; checking=1;

for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
