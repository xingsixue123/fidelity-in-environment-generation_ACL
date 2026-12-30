`timescale 1ns/1ps
module tb;
reg completed=0;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule oracle(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
wire [31:0] expected = {ALUResult_ref};
wire [31:0] actual = {ALUResult_dut};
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
function automatic [31:0] edgeval(input integer x);
case(x) 0:edgeval=0;1:edgeval=1;2:edgeval=-1;3:edgeval=32'h80000000;4:edgeval=32'h7fffffff;5:edgeval=31;6:edgeval=32;7:edgeval=63;8:edgeval=32'hffff0000;9:edgeval=32'h55555555;10:edgeval=32'haaaaaaaa;default:edgeval=32'h80000001;endcase endfunction
initial begin
SrcA='0; SrcB='0; Operation='0;
#1; checking=1;

for(k=0;k<16;k=k+1) if(k!=11) begin
Operation=k;
for(i=0;i<12;i=i+1) for(j=0;j<12;j=j+1) begin SrcA=edgeval(i);SrcB=edgeval(j);step();end
for(i=0;i<64;i=i+1) begin SrcA=32'h80000001;SrcB=i;step();end
for(i=0;i<300;i=i+1) begin SrcA=rnd(); SrcB=(i%5==0)?SrcA:rnd(); step(); end
end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
